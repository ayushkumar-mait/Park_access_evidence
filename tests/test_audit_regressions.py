"""Audit-only tests. Failures expose defects; production files are not edited."""
from pathlib import Path
import sys,json
import numpy as np,pandas as pd,geopandas as gpd,networkx as nx,pytest
from shapely.geometry import box,Point,LineString,Polygon
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.accessibility.park_access import classify_parks
from src.accessibility.park_entrances import entrances
from src.accessibility.pedestrian_network import Network
from src.accessibility.walking_accessibility import distances_to_sources
from src.population.population_analysis import coverage_statistics,demand_from_raster
from src.data.validation import clean_vector,validate_within
from src.suitability.scoring import score,normalize
from src.suitability.optimization import select_sites
from src.land.candidate_generation import generate
from src.land.exclusions import exclusion_layer

def fixture():
 g=nx.MultiDiGraph(crs='EPSG:32643');g.add_node(1,x=780000,y=1430050);g.add_node(2,x=780100,y=1430050);g.add_node(3,x=780150,y=1430050);g.add_edge(1,2,length=100);g.add_edge(1,2,length=120)
 return Network(g)
def park():return gpd.GeoDataFrame({'park_id':['p'],'access':['yes'],'foot':['no'],'leisure':['park']},geometry=[box(780000,1430000,780100,1430100)],crs=32643)
def test_foot_denial_overrides_park_access():assert not classify_parks(park()).iloc[0].strict_eligible
def test_foot_denial_overrides_entrance_access():
 gate=gpd.GeoDataFrame({'access':['yes'],'foot':['no']},geometry=[Point(780000,1430050)],crs=32643)
 assert entrances(classify_parks(park()),fixture(),gate,scenario='strict').empty
def test_contained_open_land_not_duplicate():
 b=gpd.GeoDataFrame(geometry=[box(0,0,300,300)],crs=32643);land=gpd.GeoDataFrame(geometry=[box(0,0,200,200),box(20,20,120,120)],crs=32643);ex=gpd.GeoDataFrame(geometry=[],crs=32643)
 c=generate(land,ex,b,min_area=5000);assert len(c)==1

def test_directed_parallel_and_disconnected():
 net=fixture();costs,_=distances_to_sources(net.graph,[(2,7,'p')]);assert costs[1]==107 and 3 not in costs
 assert 2 not in distances_to_sources(net.graph,[(1,0,'p')])[0]
def test_nonmetric_crs_rejected():
 g=nx.MultiDiGraph(crs='EPSG:4326');g.add_node(1,x=77,y=13)
 with pytest.raises(ValueError):Network(g)
def test_invalid_geometry_repaired():
 a=gpd.GeoDataFrame(geometry=[Polygon([(0,0),(10,10),(0,10),(10,0),(0,0)])],crs=32643);assert clean_vector(a,polygons=True).is_valid.all()
def test_outside_boundary_rejected():
 with pytest.raises(ValueError):validate_within(gpd.GeoDataFrame(geometry=[Point(5,5)],crs=32643),gpd.GeoDataFrame(geometry=[box(0,0,1,1)],crs=32643))
def test_unknown_gate_does_not_create_strict_park():
 p=park();p['access']=None;p['foot']=None
 gate=gpd.GeoDataFrame(geometry=[Point(780000,1430050)],crs=32643)
 assert entrances(classify_parks(p),fixture(),gate,scenario='strict').empty
def test_duplicate_population_rejected():
 with pytest.raises(ValueError):coverage_statistics(pd.DataFrame({'cell_id':['a','a'],'population':[1,1],'walking_distance_m':[0,0]}),[500])
def test_nonfinite_normalization_rejected():
 with pytest.raises(ValueError):normalize([1,np.inf])
def test_constant_normalization():assert np.array_equal(normalize([5,5]),[0,0])
def test_missing_exclusion_schema_rejected():
 b=gpd.GeoDataFrame(geometry=[box(0,0,20,20)],crs=32643)
 with pytest.raises(ValueError):exclusion_layer(b,b,b)
def test_missing_graph_source_ignored_not_phantom_route():assert distances_to_sources(fixture().graph,[(999,0,'x')])==({},{})
def test_population_nodata_and_partial_boundary(tmp_path):
 import rasterio
 from rasterio.transform import from_origin
 path=tmp_path/'population.tif'
 with rasterio.open(path,'w',driver='GTiff',width=2,height=1,count=1,dtype='float32',crs=32643,transform=from_origin(0,100,100,100),nodata=-9999) as f:f.write(np.array([[100,-9999]],dtype='float32'),1)
 b=gpd.GeoDataFrame(geometry=[box(0,0,150,100)],crs=32643);d,s=demand_from_raster(path,b);assert d.population.sum()==100 and s['nodata_boundary_cells']==1
def test_greedy_increment_not_score_sort():
 c=pd.DataFrame({'candidate_id':['a','b','c'],'physical_status':['passed_mapped_constraints']*3,'suitability_score':[1,.5,.1]})
 selected,ids=select_sites(c,{'a':{'x'},'b':{'x','y'},'c':{'z'}},{'x':5,'y':10,'z':8},3)
 assert selected.candidate_id.tolist()==['b','c'] and selected.newly_served_population.sum()==23

def test_pipeline_clears_supplemental_results_before_rerun(tmp_path):
 from src.pipeline import Pipeline
 out=tmp_path/'output';(out/'reports').mkdir(parents=True);(out/'vector').mkdir()
 (out/'reports/layers.json').write_text('{}')
 (out/'reports/supplemental_layers.json').write_text(json.dumps({'top10_candidate_locations':{'file':'vector/top10_candidate_locations.gpkg'}}))
 stale=out/'vector/top10_candidate_locations.gpkg';stale.write_text('OLD RESEARCH RESULT')
 Pipeline({'_root':tmp_path,'paths':{'output':'output'},'study_area':{'name':'audit-only'}},maps=False)
 assert not stale.exists(),'Supplemental old recommendations survive a new run and remain advertised to dashboard'
