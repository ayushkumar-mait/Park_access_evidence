import numpy as np
import geopandas as gpd
import networkx as nx
import pytest
from shapely.geometry import Point,box
from src.accessibility.walking_accessibility import analyze,distances_to_sources,candidate_coverage
from src.accessibility.park_entrances import entrances as create_entrances
from src.accessibility.pedestrian_network import Network

def test_known_shortest_path(network):
    d,label=distances_to_sources(network.graph,[(1,10,'p')])
    assert d[3]==910 and label[3]=='p'

def test_disconnected(network,demand,entrances):
    out=analyze(demand,network,entrances,100,[500,800,1000])
    assert out.iloc[2].network_status=='no_reachable_park'
    assert np.isinf(out.iloc[2].walking_distance_m)
    assert not out.iloc[2].served_1000m

def test_exact_threshold(network,demand,entrances):
    out=analyze(demand,network,entrances,100,[910])
    assert out.iloc[1].served_910m

def test_origin_connector(network,demand,entrances):
    demand.loc[0,'geometry']=Point(780100,1430520)
    assert analyze(demand,network,entrances,100,[500]).iloc[0].walking_distance_m==30

def test_snap_limit(network,demand,entrances):
    demand.loc[0,'geometry']=Point(780100,1430900)
    assert analyze(demand,network,entrances,100,[500]).iloc[0].network_status=='off_network'

def test_empty_sources(network,demand,entrances):
    assert np.isinf(analyze(demand,network,entrances.iloc[0:0],100,[500]).walking_distance_m).all()

def test_directional_routing():
    graph=nx.DiGraph();graph.add_edge(1,2,length=10)
    assert distances_to_sources(graph,[(2,0,'p')])[0][1]==10
    assert 2 not in distances_to_sources(graph,[(1,0,'p')])[0]

def test_entrance_cost_selects_best(network):
    d,label=distances_to_sources(network.graph,[(1,1000,'far'),(2,0,'near')])
    assert d[1]==400 and label[1]=='near'

def test_access_unknown_excluded(network):
    parks=gpd.GeoDataFrame({'park_id':['p'],'access_status':['unknown']},geometry=[box(780050,1430450,780150,1430550)],crs=32643)
    assert create_entrances(parks,network).empty

def test_estimated_entrance_flag(network):
    parks=gpd.GeoDataFrame({'park_id':['p'],'access_status':['public']},geometry=[box(780050,1430450,780150,1430550)],crs=32643)
    out=create_entrances(parks,network)
    assert not out.empty and out.verification.str.contains('unverified').all()

def test_disable_estimates(network):
    parks=gpd.GeoDataFrame({'park_id':['p'],'access_status':['public']},geometry=[box(780050,1430450,780150,1430550)],crs=32643)
    assert create_entrances(parks,network,allow_estimated=False).empty

def test_candidate_coverage(network,demand,entrances):
    out=analyze(demand,network,entrances,100,[500])
    candidates=gpd.GeoDataFrame({'candidate_id':['x']},geometry=[box(780990,1430490,781010,1430510)],crs=32643)
    cover,_=candidate_coverage(candidates,out,network,520,100)
    assert cover['x']=={'b'}

def test_nonmetric_graph_rejected():
    g=nx.MultiDiGraph(crs='EPSG:4326');g.add_node(1,x=77,y=13)
    with pytest.raises(ValueError):Network(g)

def test_negative_length_rejected():
    g=nx.MultiDiGraph(crs='EPSG:32643');g.add_node(1,x=1,y=1);g.add_edge(1,1,length=-1)
    with pytest.raises(ValueError):Network(g)

def test_barrier_connector_rejected(network,demand,entrances):
    demand.loc[0,'geometry']=Point(780100,1430550)
    network.barriers=gpd.GeoDataFrame(geometry=[box(780090,1430520,780110,1430530)],crs=32643)
    out=analyze(demand,network,entrances,100,[500])
    assert out.iloc[0].network_status=='off_network'
