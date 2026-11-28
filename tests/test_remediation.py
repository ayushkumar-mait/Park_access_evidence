"""Deterministic fixtures below are software tests, never Bengaluru observations."""
import json
from pathlib import Path
import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
import pytest
import yaml
from shapely.geometry import Point,box,LineString
from src.accessibility.park_access import classify_parks
from src.accessibility.park_entrances import entrances
from src.data.osm_extract import walkable,foot_directions,geographic_subset,build_inputs
from src.config import load_config
from src.land.candidate_generation import generate
from src.suitability.optimization import select_sites

@pytest.mark.parametrize('access,expected',[('yes','public'),('public','public'),('private','private'),('no','restricted'),('customers','restricted'),(None,'unknown')])
def test_access_evidence(access,expected):
    frame=gpd.GeoDataFrame({'access':[access],'leisure':['park']},geometry=[box(0,0,10,10)],crs=32643)
    out=classify_parks(frame)
    assert out.iloc[0].access_status==expected
    assert out.iloc[0].strict_eligible==(access in {'yes','public'})

def test_probable_requires_two_positive_signals():
    frame=gpd.GeoDataFrame({'leisure':['park']},geometry=[box(0,0,10,10)],crs=32643)
    paths=gpd.GeoDataFrame(geometry=[LineString([(-5,5),(15,5)])],crs=32643)
    gates=gpd.GeoDataFrame({'access':[None]},geometry=[Point(0,5)],crs=32643)
    assert not classify_parks(frame,paths).iloc[0].provisional_eligible
    out=classify_parks(frame,paths,gates)
    assert out.iloc[0].provisional_eligible and out.iloc[0].access_status=='unknown'
    assert not out.iloc[0].strict_eligible

def test_golf_and_institution_not_public():
    frame=gpd.GeoDataFrame({'access':['yes','yes'],'leisure':['golf_course','park'],'amenity':[None,'university']},geometry=[box(0,0,10,10),box(20,0,30,10)],crs=32643)
    assert classify_parks(frame).access_status.eq('restricted').all()

def test_strict_does_not_create_estimated_entrances(network):
    parks=gpd.GeoDataFrame({'park_id':['p'],'access_status':['public'],'strict_eligible':[True],'provisional_eligible':[True]},geometry=[box(780050,1430450,780150,1430550)],crs=32643)
    assert entrances(parks,network,scenario='strict').empty
    assert not entrances(parks,network,scenario='provisional').empty

def test_strict_explicit_mapped_entrance(network):
    parks=gpd.GeoDataFrame({'park_id':['p'],'access_status':['public'],'strict_eligible':[True],'provisional_eligible':[True]},geometry=[box(780050,1430450,780150,1430550)],crs=32643)
    gates=gpd.GeoDataFrame({'access':['yes']},geometry=[Point(780050,1430500)],crs=32643)
    out=entrances(parks,network,gates,scenario='strict')
    assert len(out)==1 and 'mapped_explicit' in out.iloc[0].verification

@pytest.mark.parametrize('tags,allowed',[({'highway':'motorway'},False),({'highway':'footway'},True),({'highway':'residential','access':'private'},False),({'highway':'residential','access':'private','foot':'yes'},True),({'highway':'path','foot':'no'},False),({'highway':'cycleway'},False)])
def test_walk_filters(tags,allowed):assert walkable(tags)==allowed

def test_pedestrian_directions():
    assert foot_directions({'oneway':'yes'})==(True,True)
    assert foot_directions({'oneway:foot':'yes'})==(True,False)
    assert foot_directions({'oneway:foot':'-1'})==(False,True)

def test_no_candidate_cap(boundary):
    polygons=[box(780000+i*30,1430000+j*30,780010+i*30,1430010+j*30) for i in range(10) for j in range(10)]
    land=gpd.GeoDataFrame(geometry=polygons,crs=32643);ex=gpd.GeoDataFrame(geometry=[],crs=32643)
    out=generate(land,ex,boundary,min_area=50,max_candidates=2,chunk_size=7)
    assert len(out)==100 and not out.attrs['generation_statistics']['count_cap_applied']

def test_parent_fragments_not_selected_twice():
    frame=pd.DataFrame({'candidate_id':['a','b','c'],'site_group_id':['same','same','other'],
        'physical_status':['passed_mapped_constraints']*3,'suitability_score':[.9,.8,.7]})
    selected,_=select_sites(frame,{'a':{'x'},'b':{'y'},'c':{'z'}},{'x':100,'y':90,'z':10},10)
    assert len(selected)==2 and selected.candidate_id.tolist()==['a','c']

def test_origin_building_egress_is_explicit(network,demand,entrances):
    from src.accessibility.walking_accessibility import analyze
    network.barriers=gpd.GeoDataFrame({'kind':['building']},geometry=[box(780080,1430480,780140,1430540)],crs=32643)
    demand.loc[0,'geometry']=Point(780120,1430520)
    out=analyze(demand,network,entrances,100,[500])
    assert out.iloc[0].assumed_origin_building_egress and out.iloc[0].network_status=='reachable'

def test_water_and_wall_graph_validation():
    from src.accessibility.network_validation import sanitize
    graph=nx.MultiDiGraph(crs='EPSG:32643')
    for i,(x,y) in enumerate([(0,0),(10,0),(0,10),(10,10)]):graph.add_node(i,x=x,y=y)
    graph.add_edge(0,1,length=10,geometry=LineString([(0,0),(10,0)]),osmid=1)
    graph.add_edge(2,3,length=10,geometry=LineString([(0,10),(10,10)]),osmid=2,bridge='yes')
    obstacles=gpd.GeoDataFrame({'kind':['water']},geometry=[box(4,-2,6,12)],crs=32643)
    cleaned,report=sanitize(graph,obstacles,None)
    assert not cleaned.has_edge(0,1) and cleaned.has_edge(2,3)
    assert report['removed_directed_water_edges_without_mapped_bridge_tunnel_ford']==1

def test_unvalidated_municipal_boundary_rejected():
    with pytest.raises(ValueError,match='unvalidated'):load_config(study_area='municipal')

def test_small_osm_file_builds_real_topology_and_polygons(tmp_path):
    cfg=load_config();cfg['_root']=tmp_path
    for d in ['data/raw','data/processed','data/cache']:(tmp_path/d).mkdir(parents=True,exist_ok=True)
    boundary=gpd.GeoDataFrame(geometry=[box(77.598,12.998,77.608,13.008)],crs=4326)
    boundary.to_file(tmp_path/cfg['study_area']['boundary'],driver='GeoJSON')
    xml='''<?xml version="1.0"?><osm version="0.6" generator="test-only">
    <node id="1" lat="13.000" lon="77.600"/><node id="2" lat="13.000" lon="77.604"/>
    <node id="3" lat="13.004" lon="77.604"/><node id="4" lat="13.004" lon="77.600"/>
    <node id="5" lat="13.002" lon="77.599"><tag k="entrance" v="yes"/><tag k="access" v="yes"/></node>
    <node id="6" lat="13.002" lon="77.602"/><node id="7" lat="13.002" lon="77.606"/>
    <node id="8" lat="13.005" lon="77.601"/><node id="9" lat="13.005" lon="77.602"/>
    <node id="10" lat="13.006" lon="77.602"/><node id="11" lat="13.006" lon="77.601"/>
    <way id="101"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/><tag k="leisure" v="park"/><tag k="access" v="yes"/></way>
    <way id="102"><nd ref="8"/><nd ref="9"/><nd ref="10"/><nd ref="11"/><nd ref="8"/><tag k="building" v="yes"/></way>
    <way id="103"><nd ref="8"/><nd ref="9"/><nd ref="10"/><nd ref="11"/><nd ref="8"/><tag k="landuse" v="military"/></way>
    <way id="201"><nd ref="5"/><nd ref="6"/><nd ref="7"/><tag k="highway" v="footway"/></way></osm>'''
    source=tmp_path/'fixture.osm';source.write_text(xml)
    subset=geographic_subset(source,tmp_path/'data/cache/local.osm.pbf',[77.598,12.998,77.608,13.008])
    stats=build_inputs(cfg,subset,{'source_url':'test-only','snapshot_utc':'TEST_ONLY'})
    assert stats['nodes']==3 and stats['directed_edges']==4
    assert stats['parks']==1 and stats['obstacles_by_kind']['building']==1 and stats['restriction_polygons']==1

def test_mapped_gate_allows_wall_connector(network):
    points=gpd.GeoDataFrame(geometry=[Point(780100,1430530)],crs=32643)
    network.barriers=gpd.GeoDataFrame({'kind':['barrier']},geometry=[LineString([(780090,1430520),(780110,1430520)])],crs=32643)
    assert network.snap(points,100)[0][0] is None
    network.passable_gates=gpd.GeoDataFrame(geometry=[Point(780100,1430520)],crs=32643)
    assert network.snap(points,100)[0][0]==1

def test_parquet_network_preserves_directed_topology(tmp_path,network):
    from src.accessibility.network_storage import write_graph,read_graph
    original=network.graph.copy();original.add_edge(3,1,length=911,geometry=LineString([(781000,1430500),(780100,1430500)]),osmid=123)
    for u,v,k,d in original.edges(keys=True,data=True):
        if 'geometry' not in d:d['geometry']=LineString([(original.nodes[u]['x'],original.nodes[u]['y']),(original.nodes[v]['x'],original.nodes[v]['y'])])
    path=write_graph(original,tmp_path/'network');restored=read_graph(path)
    assert list(restored.nodes)==list(original.nodes)
    assert set(restored.edges(keys=True))==set(original.edges(keys=True))
    assert restored[3][1][0]['length']==911

def test_bounded_sparse_routes_match_directed_networkx(network):
    graph=network.graph
    graph.add_edge(1,2,length=800)  # Parallel edge must use 400, never sum.
    for destination in [1,2,3,4]:
        for cutoff in [0,400,800,1000]:
            expected=nx.single_source_dijkstra_path_length(graph.reverse(copy=False),destination,cutoff=cutoff,weight='length')
            observed=network.bounded_costs_to(destination,cutoff)
            assert observed==pytest.approx(expected)

def test_sparse_bound_falls_back_for_nonphysical_edge_weights():
    from src.accessibility.pedestrian_network import Network
    graph=nx.MultiDiGraph(crs='EPSG:32643');graph.add_node(1,x=0,y=0);graph.add_node(2,x=1000,y=0);graph.add_edge(1,2,length=1)
    network=Network(graph)
    assert network.bounded_costs_to(2,10)[1]==1 and not network._spatial_routing_safe
