import json
from pathlib import Path
import shutil
import geopandas as gpd
import numpy as np
import osmnx as ox
import pytest
import yaml
from shapely.geometry import box,Point
from src.config import load_config
from src.pipeline import Pipeline
from src.data.preprocessing import export_vector

def test_complete_pipeline_test_only(tmp_path,boundary,network,raster_writer):
    cfg=load_config();cfg.pop('_root')
    root=tmp_path/'fixture';(root/'config').mkdir(parents=True)
    (root/'data/raw').mkdir(parents=True);(root/'data/processed').mkdir();(root/'data/cache').mkdir()
    cfg['study_area']['geographic_bounds']=[76,11,79,15]
    cfg['population'].update(year=2025,source_url='test-only deterministic fixture')
    cfg['baseline']['cell_size_m']=500
    cfg['baseline']['parks']=cfg['paths']['parks']
    cfg['land'].update(min_area_m2=100,min_compactness=0,require_restrictions=True,landcover_resolution_m=1000)
    cfg['model']['missing_heat']='block'
    cfg['heat']['min_valid_fraction']=.5
    boundary.to_file(root/cfg['study_area']['boundary'],driver='GeoJSON')
    parks=gpd.GeoDataFrame({'access':['yes'],'leisure':['park']},geometry=[box(780050,1430450,780150,1430550)],crs=32643)
    parks.to_file(root/cfg['paths']['parks'],driver='GeoJSON')
    gpd.GeoDataFrame({'landuse':['residential']},geometry=[boundary.geometry.iloc[0]],crs=32643).to_file(root/cfg['paths']['residential'],driver='GeoJSON')
    # Need at least one candidate within 100m of a graph node and population centre.
    net=network.graph
    for n,x in [(5,780500),(6,781500),(7,781500),(8,780500)]:
        net.add_node(n,x=x,y=1431500 if n in {5,6} else 1430500)
    for u,v in [(2,5),(5,6),(6,7),(7,3),(1,8)]:
        dx=net.nodes[u]['x']-net.nodes[v]['x'];dy=net.nodes[u]['y']-net.nodes[v]['y'];length=(dx*dx+dy*dy)**.5
        if length:
            net.add_edge(u,v,length=length);net.add_edge(v,u,length=length)
    # OSMnx graph projection expects unsimplified lat/lon only if CRS differs. Save projected with simplified flag.
    net.graph['simplified']=True
    if Path(cfg['paths']['network']).suffix=='.json':
        from src.accessibility.network_storage import write_graph
        write_graph(net,(root/cfg['paths']['network']).parent)
    else:ox.save_graphml(net,root/cfg['paths']['network'])
    for key,array,nodata in [('population',np.array([[50,100],[30,80]],dtype='float32'),-9999),('landcover',np.array([[30,30],[50,50]],dtype='uint8'),0)]:
        p=raster_writer(key+'.tif',array,nodata=nodata);shutil.copy2(p,root/cfg['paths'][key])
    gpd.GeoDataFrame({'kind':['building']},geometry=[box(780000,1430000,780010,1430010)],crs=32643).to_file(root/cfg['paths']['obstacles'],driver='GPKG')
    gpd.GeoDataFrame({'restriction':['test']},geometry=[box(780000,1430000,780005,1430005)],crs=32643).to_file(root/cfg['paths']['restrictions'],driver='GPKG')
    scene={'scene_id':'TEST_ONLY','platform':'LANDSAT_9','collection':'02','processing_level':'L2SP','datetime':'2025-04-01T05:00:00Z','cloud_cover_percent':0}
    for key,value in [('st_b10',45000),('qa_pixel',0),('qa_radsat',0),('st_qa',100)]:
        p=raster_writer(key+'.tif',np.full((2,2),value,dtype='int16' if key=='st_qa' else 'uint16'),nodata=-9999 if key=='st_qa' else 65535)
        shutil.copy2(p,root/'data/raw'/p.name);scene[key]=p.name
    (root/cfg['paths']['landsat_manifest']).write_text(json.dumps({'scenes':[scene]}))
    conf=root/'config/config.yaml';conf.write_text(yaml.safe_dump(cfg))
    report=Pipeline(load_config(conf),maps=False).run('full')
    assert report['status']=='complete',report['stages']
    assert report['metrics']['optimization']['additional_population']>0
    assert report['metrics']['optimization']['additional_population']<=260
    output=root/'output'
    for name in ['study_boundary','walking_accessibility','suitability','selected_sites','before_after']:
        assert not gpd.read_file(output/f'vector/{name}.gpkg').empty
    # The dashboard's exact read contract.
    layers=json.loads((output/'reports/layers.json').read_text())
    assert all((output/x['file']).exists() for x in layers.values())
    json.loads((output/'vector/walking_accessibility.geojson').read_text(),parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))

    # Exercise scenario controls against this isolated full-output fixture.
    from streamlit.testing.v1 import AppTest
    (root/'dashboard').mkdir()
    shutil.copy2(Path(__file__).resolve().parents[1]/'dashboard/app.py',root/'dashboard/app.py')
    app=AppTest.from_file(str(root/'dashboard/app.py')).run(timeout=30)
    assert not app.exception,[e.message for e in app.exception]
    next(w for w in app.selectbox if w.label=='Suitability scenario').set_value('custom').run(timeout=30)
    assert not app.exception,[e.message for e in app.exception]
    app.slider[0].set_value(.5).run(timeout=30)
    assert not app.exception,[e.message for e in app.exception]
    app.slider[-1].set_value(1).run(timeout=30)
    assert not app.exception,[e.message for e in app.exception]


def test_unknown_access_not_public():
    from src.data.preprocessing import prepare
    cfg=load_config();cfg['paths']['parks']='data/raw/bangalore_parks.geojson';cfg['paths'].pop('legacy_parks',None);_,parks,_,_=prepare(cfg)
    assert not parks.access_status.eq('public').any()

def test_geojson_infinite_distances_are_null(tmp_path,boundary):
    frame=gpd.GeoDataFrame({'walking_distance_m':[np.inf]},geometry=[Point(780100,1430100)],crs=32643)
    path=tmp_path/'test.geojson';export_vector(frame,path,boundary)
    assert json.loads(path.read_text())['features'][0]['properties']['walking_distance_m'] is None
