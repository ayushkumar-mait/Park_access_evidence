"""Build all OSM-derived inputs from one reference-complete regional PBF subset.

No intersections are invented from crossing lines: graph connectivity uses OSM
node IDs, preserving mapped bridges/tunnels. Large regional files are not bundled.
"""
import argparse
from collections import Counter
from datetime import datetime,timezone
import hashlib
import json
import logging
from pathlib import Path
import time
import geopandas as gpd
import networkx as nx
import numpy as np
import osmium
from pyproj import Transformer
import requests
from shapely import from_wkb,make_valid,prepare,intersects
from shapely.geometry import Point,LineString,box
from .validation import checksum,clean_vector,validate_boundary
from ..config import load_config,resolve

LOG=logging.getLogger(__name__)
REGIONAL_URL='https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf'
ALLOWED_HIGHWAYS={'footway','pedestrian','path','steps','living_street','residential','unclassified','tertiary','tertiary_link','secondary','secondary_link','primary','primary_link','service','track','road'}
DENIED={'no','private','customers','permit','members','agricultural','forestry'}

def walkable(tags):
    foot=tags.get('foot','').lower();access=tags.get('access','').lower()
    if foot in DENIED:return False
    if access in DENIED and foot not in {'yes','designated','permissive','public'}:return False
    highway=tags.get('highway','')
    return highway in ALLOWED_HIGHWAYS or (highway in {'cycleway','trunk','trunk_link'} and foot in {'yes','designated','public'})

def foot_directions(tags):
    direction=tags.get('oneway:foot','').lower()
    if direction in {'yes','1','true'}:return (True,False)
    if direction=='-1':return (False,True)
    if tags.get('conveying')=='forward':return (True,False)
    if tags.get('conveying')=='backward':return (False,True)
    return (True,True)  # Motor-vehicle oneway is not a pedestrian restriction.

def download_regional(destination,url=REGIONAL_URL,max_bytes=800_000_000):
    """Resume bounded HTTP downloads and verify the provider checksum."""
    destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():return destination
    temporary=destination.with_suffix('.part');partial_meta=temporary.with_suffix('.http.json')
    last_error=None
    for attempt in range(3):
        offset=temporary.stat().st_size if temporary.exists() else 0
        headers={'Range':f'bytes={offset}-'} if offset else {}
        if offset and partial_meta.exists():
            prior=json.loads(partial_meta.read_text())
            if prior.get('last_modified'):headers['If-Range']=prior['last_modified']
        try:
            response=requests.get(url,headers=headers,stream=True,timeout=(20,120));response.raise_for_status()
            if offset and response.status_code==200:
                LOG.warning('Source changed or no range support; restarting rather than mixing snapshots');offset=0
            elif offset and (response.status_code!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {offset}-')):
                raise ValueError('Unsafe download resume response')
            expected=int(response.headers['Content-Range'].split('/')[-1]) if response.status_code==206 else int(response.headers.get('Content-Length',0))
            if expected>max_bytes:raise ValueError('Regional extract exceeds byte budget')
            partial_meta.write_text(json.dumps({'last_modified':response.headers.get('Last-Modified'),'expected_bytes':expected}))
            size=offset
            with temporary.open('ab' if offset else 'wb') as f:
                for block in response.iter_content(1024*1024):
                    size+=len(block)
                    if size>max_bytes:raise ValueError('Download exceeds byte budget')
                    f.write(block)
            if expected and size!=expected:raise ValueError('Incomplete regional download')
            provider=requests.get(url+'.md5',timeout=30);provider.raise_for_status()
            digest=hashlib.md5()
            with temporary.open('rb') as f:
                for block in iter(lambda:f.read(1024*1024),b''):digest.update(block)
            if digest.hexdigest()!=provider.text.split()[0]:raise ValueError('Provider MD5 mismatch; do not mix OSM snapshots')
            temporary.replace(destination)
            metadata={'source_url':url,'bytes':size,'md5':digest.hexdigest(),'provider_md5_verified':True,'sha256':checksum(destination),
                'http_last_modified':response.headers.get('Last-Modified'),'license':'ODbL 1.0'}
            destination.with_suffix('.source.json').write_text(json.dumps(metadata,indent=2));partial_meta.unlink(missing_ok=True)
            return destination
        except (requests.RequestException,OSError) as error:
            last_error=error;LOG.warning('Download interrupted; retaining %s for bounded resume: %s',temporary,error)
    raise RuntimeError('Regional download failed after three attempts; partial bytes retained') from last_error

def geographic_subset(source,destination,bounds):
    """Select bbox nodes and touching ways, then complete referenced ways/nodes.

    Multipolygon/protected relations touching selected ways are kept. Nested
    relations are completed two levels. Relations containing the entire bbox
    without any member vertex inside it can be missed: report this limitation.
    """
    source=Path(source);destination=Path(destination);signature={'source_sha256':checksum(source),'bounds':list(bounds),'algorithm':'bbox-node+touching-way+area-relation;backrefs-depth2-v1'}
    meta=destination.with_suffix('.metadata.json')
    if destination.exists() and meta.exists() and json.loads(meta.read_text()).get('signature')==signature:return destination
    west,south,east,north=bounds
    class Selector(osmium.SimpleHandler):
        def __init__(self,writer):super().__init__();self.writer=writer;self.nodes=set();self.ways=set();self.counts=Counter()
        def node(self,n):
            if n.location.valid() and west<=n.location.lon<=east and south<=n.location.lat<=north:
                self.nodes.add(n.id);self.writer.add_node(n);self.counts['nodes']+=1
        def way(self,w):
            if any(n.ref in self.nodes for n in w.nodes):
                self.ways.add(w.id);self.writer.add_way(w);self.counts['ways']+=1
        def relation(self,r):
            tags=dict(r.tags)
            relevant=tags.get('type') in {'multipolygon','boundary'} and (any(k in tags for k in ['building','leisure','landuse','natural','water','waterway','military','access']) or tags.get('boundary') in {'protected_area','national_park'})
            if relevant and any(m.type=='w' and m.ref in self.ways for m in r.members):
                self.writer.add_relation(r);self.counts['relations']+=1
    start=time.perf_counter();destination.parent.mkdir(parents=True,exist_ok=True)
    with osmium.BackReferenceWriter(str(destination),str(source),overwrite=True,remove_tags=False,relation_depth=2) as writer:
        selector=Selector(writer);selector.apply_file(str(source))
    result={'signature':signature,'selected_counts':dict(selector.counts),'seconds':time.perf_counter()-start,'sha256':checksum(destination)}
    meta.write_text(json.dumps(result,indent=2));LOG.info('Spatial PBF subset: %s',result['selected_counts'])
    return destination

def build_inputs(cfg,subset,source_metadata=None):
    import osmnx as ox
    from .download import record
    boundary=validate_boundary(gpd.read_file(resolve(cfg,'boundary')),cfg['study_area']['geographic_bounds']).to_crs(cfg['study_area']['metric_crs'])
    buffer_m=cfg.get('acquisition',{}).get('network_buffer_m',1500)
    buffered=boundary.geometry.union_all().buffer(buffer_m);prepare(buffered)
    project=Transformer.from_crs(4326,boundary.crs,always_xy=True)
    factory=osmium.geom.WKBFactory();graph=nx.MultiDiGraph(crs=str(boundary.crs),simplified=False,source='Geofabrik OSM regional PBF',network_buffer_m=buffer_m)
    parks=[];obstacles=[];restrictions=[];entrances=[];barriers=[];node_tags={};counts=Counter()
    source_url=(source_metadata or {}).get('source_url',REGIONAL_URL)
    def attributes(tags,osm_id):
        # Keep complete original tags as auditable JSON, plus fields used in classification.
        return {**{k:tags.get(k) for k in ['name','leisure','landuse','access','foot','operator','operator:type','ownership','amenity','entrance','barrier','opening_hours']},
                'osm_id':osm_id,'source_url':source_url,'tags_json':json.dumps(tags,sort_keys=True),'evidence_date':(source_metadata or {}).get('snapshot_utc','unknown')}
    class Builder(osmium.SimpleHandler):
        def node(self,n):
            tags=dict(n.tags)
            if not tags:return
            x,y=project.transform(n.location.lon,n.location.lat);point=Point(x,y)
            if not buffered.intersects(point):return
            if 'barrier' in tags or 'access' in tags or 'foot' in tags:node_tags[n.id]=tags
            if tags.get('entrance') not in {None,'no','emergency','service'} or tags.get('barrier') in {'gate','kissing_gate','swing_gate','stile','entrance'}:
                entrances.append({**attributes(tags,f'node/{n.id}'),'mapped_node_id':str(n.id),'verification':'mapped_osm_not_field_verified','geometry':point})
            if tags.get('barrier') in {'wall','fence','block'} or tags.get('foot') in DENIED or tags.get('access') in DENIED:
                barriers.append({**attributes(tags,f'node/{n.id}'),'geometry':point})
        def way(self,w):
            tags=dict(w.tags)
            if 'highway' not in tags and 'railway' not in tags and tags.get('barrier') not in {'wall','fence'}:return
            if len(w.nodes)<2 or any(not n.location.valid() for n in w.nodes):counts['incomplete_way']+=1;return
            lon=[n.location.lon for n in w.nodes];lat=[n.location.lat for n in w.nodes];xx,yy=project.transform(lon,lat)
            line=LineString(zip(xx,yy))
            if not buffered.intersects(line):return
            osm_id=f'way/{w.id}'
            if 'highway' in tags or tags.get('railway') in {'rail','light_rail','subway','tram','narrow_gauge'}:
                kind='road' if 'highway' in tags else 'railway'
                # Underground rail does not remove surface land; preserve its provenance in the graph/source only.
                if not (kind=='railway' and tags.get('tunnel')=='yes'):
                    default_buffer=1.5 if tags.get('highway') in {'footway','path','steps','pedestrian','cycleway'} else cfg['land']['road_buffer_m']
                    width=tags.get('width','')
                    try:buffer=float(width)/2 if width else (cfg['land']['railway_buffer_m'] if kind=='railway' else default_buffer)
                    except ValueError:buffer=cfg['land']['railway_buffer_m'] if kind=='railway' else default_buffer
                    obstacles.append({**attributes(tags,osm_id),'kind':kind,'buffer_m':max(0,buffer),'buffer_basis':'OSM width/2 where numeric; otherwise configured screening assumption','geometry':line})
            if tags.get('barrier') in {'wall','fence'}:
                obstacles.append({**attributes(tags,osm_id),'kind':'barrier','buffer_m':.5,'buffer_basis':'mapped barrier alignment, conservative 0.5m screening','geometry':line})
            if not walkable(tags):return
            forward,backward=foot_directions(tags)
            for i in range(len(w.nodes)-1):
                a=w.nodes[i];b=w.nodes[i+1]
                length=float(np.hypot(xx[i+1]-xx[i],yy[i+1]-yy[i]))
                if length<=0:continue
                segment=LineString([(xx[i],yy[i]),(xx[i+1],yy[i+1])])
                if not buffered.intersects(segment):continue
                for n,x,y in [(a,xx[i],yy[i]),(b,xx[i+1],yy[i+1])]:graph.add_node(n.ref,x=float(x),y=float(y))
                edge={'length':length,'osmid':int(w.id),'highway':tags['highway'],'geometry':segment,
                      **{k:tags[k] for k in ['foot','access','bridge','tunnel','layer','level','oneway:foot'] if k in tags}}
                if forward:graph.add_edge(a.ref,b.ref,**edge)
                if backward:graph.add_edge(b.ref,a.ref,**{**edge,'geometry':LineString(list(segment.coords)[::-1])})
        def area(self,a):
            counts['areas_seen']+=1
            if counts['areas_seen']%100000==0:LOG.info('Processed %s areas; retained buildings/roads: %s',counts['areas_seen'],len(obstacles))
            tags=dict(a.tags)
            is_park=tags.get('leisure') in {'park','garden','playground','golf_course','nature_reserve'} or tags.get('landuse') in {'recreation_ground','grass'}
            is_building='building' in tags and tags['building']!='no'
            is_water=tags.get('natural')=='water' or tags.get('waterway')=='riverbank' or 'water' in tags
            restriction=tags.get('boundary') in {'protected_area','national_park'} or tags.get('leisure')=='nature_reserve' or tags.get('landuse') in {'military','forest','cemetery'} or tags.get('amenity') in {'school','college','university','hospital','prison'} or tags.get('access') in DENIED
            if not(is_park or is_building or is_water or restriction):return
            try:geom=make_valid(from_wkb(factory.create_multipolygon(a)))
            except Exception:counts['invalid_area']+=1;return
            from shapely.ops import transform as geometry_transform
            geom=geometry_transform(project.transform,geom)
            if not buffered.intersects(geom):return
            osm_id=f'{"way" if a.from_way() else "relation"}/{a.orig_id()}'
            attr=attributes(tags,osm_id)
            if is_park:parks.append({**attr,'geometry':geom})
            if is_building:obstacles.append({**attr,'kind':'building','buffer_m':0.,'buffer_basis':'mapped polygon','geometry':geom})
            if is_water:obstacles.append({**attr,'kind':'water','buffer_m':0.,'buffer_basis':'mapped polygon','geometry':geom})
            if restriction:restrictions.append({**attr,'restriction_basis':'OSM mapped ecological/institutional/access restriction; not legal authentication','legal_verification':'unverified','geometry':geom})
    start=time.perf_counter();builder=Builder();builder.apply_file(str(subset),locations=True,idx='flex_mem')
    remove=[]
    for node,tags in node_tags.items():
        if node not in graph:continue
        graph.nodes[node].update({k:tags[k] for k in ['barrier','access','foot'] if k in tags})
        if tags.get('foot') in DENIED or (tags.get('access') in DENIED and tags.get('foot') not in {'yes','designated','public'}):remove.append(node)
        elif tags.get('barrier') in {'wall','fence','block'} and tags.get('foot') not in {'yes','designated','public'}:remove.append(node)
    graph.remove_nodes_from(remove)
    graph.remove_nodes_from(list(nx.isolates(graph)))
    if graph.number_of_edges()==0:raise ValueError('No walkable network from extract; check bounds, references and access rules')
    resolve(cfg,'network').parent.mkdir(parents=True,exist_ok=True)
    if resolve(cfg,'network').suffix=='.json':
        from ..accessibility.network_storage import write_graph
        write_graph(graph,resolve(cfg,'network').parent)
    else:ox.save_graphml(graph,resolve(cfg,'network'))
    def save(rows,path,polygons=False,clip=True):
        if rows:frame=gpd.GeoDataFrame(rows,crs=boundary.crs)
        else:frame=gpd.GeoDataFrame({'source_url':[]},geometry=[],crs=boundary.crs)
        frame=clean_vector(frame,boundary if clip else None,polygons=polygons)
        # Keep tagged current source polygons. Raw gates retain network buffer, analysis exports clip later.
        frame.to_file(path,driver='GPKG');return frame
    current_parks=save(parks,cfg['_root']/'data/raw/parks_tagged.gpkg',True)
    obs=save(obstacles,resolve(cfg,'obstacles'))
    restricted=save(restrictions,resolve(cfg,'restrictions'),True)
    gates=save(entrances,resolve(cfg,'entrances'),clip=False)
    barrier=save(barriers,cfg['_root']/'data/raw/mapped_barriers.gpkg',clip=False)
    _,walk_edges=ox.graph_to_gdfs(graph)
    walk_edges.reset_index()[['u','v','length','geometry']].to_parquet(cfg['_root']/'data/processed/walkable_edges.parquet',index=False)
    stats={'nodes':graph.number_of_nodes(),'directed_edges':graph.number_of_edges(),'weak_components':nx.number_weakly_connected_components(graph),
        'largest_component_nodes':len(max(nx.weakly_connected_components(graph),key=len)),'network_buffer_m':buffer_m,
        'parks':len(current_parks),'mapped_access_points':len(gates),'obstacles_by_kind':obs.kind.value_counts().to_dict() if 'kind' in obs else {},
        'restriction_polygons':len(restricted),'removed_restricted_nodes':len(remove),'source_issues':dict(counts),'processing_seconds':round(time.perf_counter()-start,3),
        'completeness':'OSM mapped coverage only; no claim of complete buildings/rights/protected boundaries',
        'limitations':['Area relations enclosing bbox without member vertices inside may be absent.','OSM access tags and gates are mapping evidence, not field/ownership verification.','Conditional access/opening hours are retained in tags but not time-dependent routing.','Authoritative statutory protected-area and parcel verification remains unverified.']}
    (cfg['_root']/'data/processed/osm_completeness.json').write_text(json.dumps(stats,indent=2))
    record(cfg,'regional_osm_inputs',{'status':'acquired','provider':'Geofabrik / OpenStreetMap contributors','license':'ODbL 1.0',
        'source_url':source_url,'subset_sha256':checksum(subset),'source_metadata':source_metadata,'statistics':stats})
    return stats

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config');parser.add_argument('--pbf');parser.add_argument('--download',action='store_true');parser.add_argument('--source-metadata')
    args=parser.parse_args();cfg=load_config(args.config);logging.basicConfig(level=logging.INFO)
    source=Path(args.pbf) if args.pbf else cfg['_root']/'data/cache/regional/southern-zone.osm.pbf'
    if args.download:download_regional(source,cfg.get('acquisition',{}).get('regional_url',REGIONAL_URL),cfg.get('acquisition',{}).get('max_regional_bytes',800_000_000))
    if not source.exists():parser.error('Regional PBF missing: provide --pbf FILE or --download')
    boundary=gpd.read_file(resolve(cfg,'boundary')).to_crs(cfg['study_area']['metric_crs'])
    buffered=gpd.GeoSeries([boundary.geometry.union_all().buffer(cfg.get('acquisition',{}).get('network_buffer_m',1500))],crs=boundary.crs).to_crs(4326)
    target=cfg['_root']/'data/cache/bengaluru.osm.pbf'
    if source.resolve()==target.resolve():
        metadata=target.with_suffix('.metadata.json')
        if metadata.exists():
            w,s,e,n=json.loads(metadata.read_text())['signature']['bounds'];a,b,c,d=buffered.total_bounds
            if a<w-1e-8 or b<s-1e-8 or c>e+1e-8 or d>n+1e-8:raise ValueError('Cached subset does not cover requested routing buffer; use regional PBF')
        subset=source
    else:subset=geographic_subset(source,target,buffered.total_bounds)
    if args.source_metadata:meta=json.loads(Path(args.source_metadata).read_text())
    elif source.with_suffix('.source.json').exists():meta=json.loads(source.with_suffix('.source.json').read_text())
    elif source.resolve()==target.resolve() and (cfg['_root']/'data/raw/osm_source_metadata.json').exists():
        saved=json.loads((cfg['_root']/'data/raw/osm_source_metadata.json').read_text())
        signature=json.loads(target.with_suffix('.metadata.json').read_text()).get('signature',{}) if target.with_suffix('.metadata.json').exists() else {}
        if saved.get('sha256')==signature.get('source_sha256') and saved.get('sha256'):
            meta={**saved,'subset_sha256':checksum(source),'provenance_note':'Parent metadata preserved only after parent hash matches subset signature'}
        else:meta={'source_url':REGIONAL_URL,'sha256':checksum(source)}
    else:meta={'source_url':REGIONAL_URL,'sha256':checksum(source)}
    reader=osmium.io.Reader(str(source));timestamp=reader.header().get('osmosis_replication_timestamp');reader.close()
    if timestamp:meta['snapshot_utc']=timestamp
    else:meta.setdefault('snapshot_utc','unknown; subset header has no timestamp')
    (cfg['_root']/'data/raw/osm_source_metadata.json').write_text(json.dumps(meta,indent=2))
    print(json.dumps(build_inputs(cfg,subset,meta),indent=2))

if __name__=='__main__':main()
