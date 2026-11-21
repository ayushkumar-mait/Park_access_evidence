"""Explicit, logged acquisition; public COG windows avoid national raster downloads."""
import argparse
from datetime import datetime,timezone
import json
import math
from pathlib import Path
import shutil
import geopandas as gpd
import pandas as pd
import requests
from ..config import load_config,resolve
from .validation import checksum,validate_boundary

SOURCES={
 'worldcover':'https://esa-worldcover.org/en/data-access',
 'population':'https://hub.worldpop.org/',
 'landsat':'https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-temperature',
 'osm':'https://www.openstreetmap.org/copyright'}

def record(cfg,name,details):
    p=cfg['_root']/'data/acquisition_log.json';old=json.loads(p.read_text()) if p.exists() else []
    old.append({'dataset':name,'acquired_utc':datetime.now(timezone.utc).isoformat(),**details})
    p.write_text(json.dumps(old,indent=2))

def clip_raster(source,boundary,destination,nodata_override=None):
    import rasterio
    from rasterio.mask import mask
    with rasterio.Env(GDAL_HTTP_TIMEOUT='45',GDAL_HTTP_MAX_RETRY='1',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif'):
        with rasterio.open(source) as ds:
            if ds.crs is None:raise ValueError('Raster source CRS missing')
            data,tr=mask(ds,boundary.to_crs(ds.crs).geometry,crop=True,filled=False)
            profile=ds.profile.copy();nodata=nodata_override if nodata_override is not None else (ds.nodata if ds.nodata is not None else (0 if ds.dtypes[0].startswith('uint') else -9999))
            profile.update(height=data.shape[1],width=data.shape[2],transform=tr,nodata=nodata,compress='deflate')
            Path(destination).parent.mkdir(parents=True,exist_ok=True)
            with rasterio.open(destination,'w',**profile) as out:out.write(data.filled(nodata))
    return Path(destination)

def acquire_worldcover(cfg,boundary):
    from rasterio.merge import merge
    import rasterio
    import tempfile
    west,south,east,north=boundary.to_crs(4326).total_bounds;tiles=[]
    # WorldCover classification tiles are 3° by 3°. Preserve 2021 v200 vintage.
    for lat in range(math.floor(south/3)*3,math.floor(north/3)*3+1,3):
        for lon in range(math.floor(west/3)*3,math.floor(east/3)*3+1,3):
            tile=f'{"N" if lat>=0 else "S"}{abs(lat):02d}{"E" if lon>=0 else "W"}{abs(lon):03d}'
            url=f'https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif'
            p=cfg['_root']/f'data/cache/worldcover_{tile}.tif'
            if not p.exists():clip_raster(url,boundary,p)
            tiles.append((p,url))
    datasets=[rasterio.open(p) for p,_ in tiles]
    try:
        data,tr=merge(datasets);profile=datasets[0].profile.copy();profile.update(height=data.shape[1],width=data.shape[2],transform=tr)
        target=resolve(cfg,'landcover')
        with rasterio.open(target,'w',**profile) as out:out.write(data)
    finally:
        for ds in datasets:ds.close()
    record(cfg,'worldcover',{'status':'acquired','source_urls':[u for _,u in tiles],'vintage':2021,'license':'CC BY 4.0','resolution':'10 m','sha256':checksum(target)})

def acquire_osm(cfg,boundary,kind):
    import osmnx as ox
    ox.settings.use_cache=True;ox.settings.cache_folder=str(cfg['_root']/'data/cache/osmnx')
    ox.settings.requests_timeout=60;ox.settings.overpass_rate_limit=True
    ox.settings.http_user_agent='BengaluruParkAnalysis/1.0 (local academic GIS research)'
    if cfg.get('acquisition',{}).get('overpass_url'):ox.settings.overpass_url=cfg['acquisition']['overpass_url']
    polygon=boundary.to_crs(4326).geometry.union_all()
    if kind=='network':
        # Unsimplified graph retains all OSM path vertices and minimizes node-snap error.
        ox.settings.useful_tags_way=list(set(ox.settings.useful_tags_way+['foot','access','oneway:foot','barrier']))
        graph=ox.graph_from_polygon(polygon,network_type='walk',simplify=False,retain_all=True,truncate_by_edge=True)
        # OSMnx walk networks are bidirectional. Enforce explicit foot direction and access tags.
        delete=[]
        for u,v,k,d in graph.edges(keys=True,data=True):
            if str(d.get('foot','')).lower() in {'no','private'} or str(d.get('access','')).lower() in {'no','private','customers','permit','members'}:
                delete.append((u,v,k));continue
            foot_oneway=str(d.get('oneway:foot','')).lower()
            if (foot_oneway in {'yes','1','true'} and d.get('reversed',False)) or (foot_oneway=='-1' and not d.get('reversed',False)):
                delete.append((u,v,k))
        graph.remove_edges_from(delete)
        graph.remove_nodes_from([n for n,d in graph.nodes(data=True) if str(d.get('barrier','')) in {'wall','fence'} or str(d.get('access','')) in {'no','private'}])
        p=resolve(cfg,'network');p.parent.mkdir(parents=True,exist_ok=True)
        if p.suffix=='.json':
            from ..accessibility.network_storage import write_graph
            graph=ox.project_graph(graph,to_crs=cfg['study_area']['metric_crs'])
            write_graph(graph,p.parent)
        else:ox.save_graphml(graph,p)
    else:
        tags={'parks':{'leisure':['park','garden','playground','golf_course'],'landuse':['recreation_ground','grass']},
              'entrances':{'entrance':True},
              'obstacles':{'building':True,'natural':'water','waterway':['riverbank'],'railway':['rail','light_rail'],'highway':True}}[kind]
        frame=ox.features_from_polygon(polygon,tags=tags).reset_index()
        if kind=='obstacles':
            def classify(row):
                if pd.notna(row.get('building')):return 'building'
                if pd.notna(row.get('highway')):return 'road'
                if pd.notna(row.get('railway')):return 'railway'
                return 'water'
            frame['kind']=frame.apply(classify,axis=1)
            frame=frame[((frame.kind.isin(['building','water']))&frame.geom_type.isin(['Polygon','MultiPolygon']))|((frame.kind.isin(['road','railway']))&frame.geom_type.isin(['LineString','MultiLineString']))]
        elif kind=='parks':frame=frame[frame.geom_type.isin(['Polygon','MultiPolygon'])]
        else:frame=frame[frame.geom_type.eq('Point')]
        # Preserve original raw data; live parks have their own file and config must opt in.
        p=cfg['_root']/'data/raw/parks_tagged.gpkg' if kind=='parks' else resolve(cfg,kind)
        for col in frame.columns:
            if col!='geometry' and frame[col].dtype==object:frame[col]=frame[col].map(lambda v:json.dumps(v) if isinstance(v,(list,dict)) else v)
        frame.to_file(p,driver='GPKG')
    record(cfg,'osm_'+kind,{'status':'acquired','source_url':'https://overpass-api.de/api/interpreter','license':'ODbL 1.0','path':str(p.relative_to(cfg['_root'])),'sha256':checksum(p),'vintage':'query timestamp'})

def ingest(cfg,key,source,metadata_path=None):
    if not metadata_path:raise ValueError('Ingestion requires --metadata with provider, source_url, vintage, license, resolution, coverage, quality_limitations')
    meta=json.loads(Path(metadata_path).read_text())
    required={'provider','source_url','vintage','license','resolution','coverage','quality_limitations'}
    if not required.issubset(meta):raise ValueError(f'Missing metadata fields: {required-set(meta)}')
    target=resolve(cfg,key);target.parent.mkdir(parents=True,exist_ok=True)
    if key=='network' and target.suffix=='.json':
        if source.startswith('https://'):raise ValueError('Network manifest ingestion requires local JSON plus its referenced Parquet parts, or local GraphML; use build_osm_inputs.py for remote PBF acquisition')
        from ..accessibility.pedestrian_network import load_network
        from ..accessibility.network_storage import write_graph
        graph=load_network(Path(source),cfg['study_area']['metric_crs']).graph
        write_graph(graph,target.parent)
        record(cfg,key,{'status':'ingested','path':str(target.relative_to(cfg['_root'])),'sha256':checksum(target),**meta})
        return
    if source.startswith('https://'):
        response=requests.get(source,timeout=60,stream=True);response.raise_for_status()
        tmp=target.with_suffix('.part')
        try:
            with tmp.open('wb') as out:
                for block in response.iter_content(1024*1024):out.write(block)
            tmp.replace(target)
        finally:tmp.unlink(missing_ok=True)
    elif Path(source).resolve()!=target.resolve():shutil.copy2(source,target)
    record(cfg,key,{'status':'ingested','path':str(target.relative_to(cfg['_root'])),'sha256':checksum(target),**meta})

def acquire_population(cfg,boundary):
    from shapely.geometry import box,mapping
    import yaml
    year=cfg['population']['year'] or 2025
    base='https://api.worldpop.org/v3'
    product=requests.get(base+'/countries/IND/files',params={'year':year},timeout=30)
    product.raise_for_status();product=product.json()
    # Request bounding box to avoid apportioning district-edge cells twice.
    body={'geojson':mapping(box(*boundary.to_crs(4326).total_bounds)),'year':year,'resolution':'100m'}
    response=requests.post(base+'/raster',json=body,timeout=120)
    response.raise_for_status()
    if 'tif' not in response.headers.get('Content-Type',''):raise ValueError('WorldPop returned non-raster response')
    target=resolve(cfg,'population');target.write_bytes(response.content)
    record(cfg,'population',{'status':'acquired','provider':'WorldPop University of Southampton','source_url':base+'/raster',
        'request':body,'product_metadata':product,'vintage':f'Global2 R2025A {year}',
        'resolution':'100 m (3 arc seconds)','units':'people_per_cell','license':'CC BY 4.0',
        'quality_limitations':'Modelled estimates; district edge counts apportioned locally once', 'sha256':checksum(target)})
    path=cfg['_root']/'config/config.yaml';doc=yaml.safe_load(path.read_text())
    doc['population'].update(year=year,source_url=base+'/raster');path.write_text(yaml.safe_dump(doc,sort_keys=False))

def acquire_landsat(cfg,boundary):
    import yaml
    base='https://planetarycomputer.microsoft.com'
    year=cfg['heat']['year'] or 2025
    search={'collections':['landsat-c2-l2'],'bbox':boundary.to_crs(4326).total_bounds.tolist(),
        'datetime':f'{year}-03-01T00:00:00Z/{year}-05-31T23:59:59Z',
        'query':{'eo:cloud_cover':{'lt':cfg['heat']['max_scene_cloud_percent']}},'limit':100}
    response=requests.post(base+'/api/stac/v1/search',json=search,timeout=45);response.raise_for_status()
    features=response.json()['features']
    # One least-cloudy scene per configured hot-season month; record selection bias.
    chosen=[]
    for month in cfg['heat']['hot_months']:
        matching=[f for f in features if int(f['properties']['datetime'][5:7])==month and f['id'].startswith(('LC08_L2SP','LC09_L2SP'))]
        if matching:chosen.append(min(matching,key=lambda f:f['properties']['eo:cloud_cover']))
    if not chosen:raise ValueError('No Landsat 8/9 L2SP scene matches requested hot season')
    manifest={'selection':'Least scene-cloud-cover image per month; first catalog page (up to 100); review spatial coverage', 'scenes':[]}
    for feature in chosen:
        props=feature['properties'];scene_id=feature['id'];assets=feature['assets']
        scene={'scene_id':scene_id,'platform':'LANDSAT_8' if scene_id.startswith('LC08') else 'LANDSAT_9',
            'collection':'02','processing_level':'L2SP','datetime':props['datetime'],'cloud_cover_percent':props['eo:cloud_cover'],
            'source_url':base+'/api/stac/v1/collections/landsat-c2-l2/items/'+scene_id,'assets':{}}
        for name,key in [('st_b10','lwir11'),('qa_pixel','qa_pixel'),('qa_radsat','qa_radsat'),('st_qa','qa')]:
            href=assets[key]['href']
            if name=='st_b10' and 'ST_B10' not in href:raise ValueError('Catalog thermal asset is not ST_B10')
            if name=='st_qa' and 'ST_QA' not in href:raise ValueError('Catalog quality asset is not ST_QA')
            target=cfg['_root']/f'data/raw/landsat/{scene_id}_{name}.tif'
            if not target.exists():
                signed=requests.get(base+'/api/sas/v1/sign',params={'href':href},timeout=30);signed.raise_for_status()
                clip_raster(signed.json()['href'],boundary,target,nodata_override=65535 if name=='qa_radsat' else None)
            scene[name]=str(target.relative_to(cfg['_root']/'data/raw'))
            scene['assets'][name]={'source_url':href,'sha256':checksum(target)}
        manifest['scenes'].append(scene)
    target=resolve(cfg,'landsat_manifest');target.write_text(json.dumps(manifest,indent=2))
    record(cfg,'landsat',{'status':'acquired','source_url':base+'/api/stac/v1','request':search,
        'scene_ids':[f['id'] for f in chosen],'license':'USGS Landsat public domain; unrestricted use',
        'resolution':'30 m delivered grid; 100 m native thermal','vintage':year,'sha256':checksum(target),
        'quality_limitations':'Least-cloud monthly sample; QA and uncertainty masks required; LST is not air temperature'})
    path=cfg['_root']/'config/config.yaml';doc=yaml.safe_load(path.read_text());doc['heat']['year']=year
    path.write_text(yaml.safe_dump(doc,sort_keys=False))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--config');parser.add_argument('--offline',action='store_true')
    parser.add_argument('--fetch',choices=['worldcover','population','landsat','network','parks','entrances','obstacles'])
    parser.add_argument('--ingest',choices=['population','landcover','obstacles','restrictions','wards','parcels','entrances','network','landsat_manifest'])
    parser.add_argument('--source');parser.add_argument('--metadata');parser.add_argument('--raster-url',help='Clip a verified population COG URL to study area')
    args=parser.parse_args();cfg=load_config(args.config)
    boundary=validate_boundary(gpd.read_file(resolve(cfg,'boundary')),cfg['study_area']['geographic_bounds'])
    if args.offline and (args.fetch or args.raster_url):parser.error('--offline forbids remote fetch')
    if args.ingest:
        if not args.source:parser.error('--ingest requires --source')
        ingest(cfg,args.ingest,args.source,args.metadata)
    if args.raster_url:
        if not args.metadata:parser.error('--raster-url requires --metadata')
        meta=json.loads(Path(args.metadata).read_text())
        required={'provider','source_url','vintage','license','resolution','coverage','quality_limitations'}
        if not required.issubset(meta):parser.error('Population metadata incomplete')
        target=clip_raster(args.raster_url,boundary,resolve(cfg,'population'))
        record(cfg,'population',{'status':'acquired','sha256':checksum(target),**meta})
    if args.fetch:
        try:
            if args.fetch=='worldcover':acquire_worldcover(cfg,boundary)
            elif args.fetch=='population':acquire_population(cfg,boundary)
            elif args.fetch=='landsat':acquire_landsat(cfg,boundary)
            else:acquire_osm(cfg,boundary,args.fetch)
        except Exception as e:
            record(cfg,args.fetch,{'status':'failed','reason':str(e)});raise
    if not (args.fetch or args.ingest or args.raster_url):
        for key in ['boundary','parks','residential','network','population','landcover','obstacles','restrictions','landsat_manifest']:
            print(f'{key}: {"available" if resolve(cfg,key).exists() else "missing"}')

if __name__=='__main__':main()
