import json
import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box,Point
from src.accessibility.park_access import stable_park_ids,pedestrian_allowed,classify_parks
from src.accessibility.walking_accessibility import matched_euclidean
from src.land.candidate_generation import generate
from src.population.population_analysis import demand_from_raster

def test_stable_ids_source_namespaced_and_reorder_invariant():
    parks=gpd.GeoDataFrame({'osm_id':['way/1','relation/1',None]},geometry=[box(0,0,10,10),box(20,0,30,10),box(40,0,50,10)],crs=32643)
    ids=stable_park_ids(parks);assert len(set(ids))==3
    assert stable_park_ids(parks.iloc[::-1])==ids[::-1]
    assert ids[0].startswith('park_way_1_') and ids[1].startswith('park_relation_1_')

def test_gate_foot_restrictions_and_explicit_override():
    assert not pedestrian_allowed({'access':'yes','foot':'no'})
    assert pedestrian_allowed({'access':'private','foot':'yes'})
    assert not pedestrian_allowed({'foot':'private'})

def test_probable_gate_with_foot_no_is_not_evidence():
    p=gpd.GeoDataFrame({'leisure':['park']},geometry=[box(0,0,10,10)],crs=32643)
    paths=gpd.GeoDataFrame(geometry=[__import__('shapely').geometry.LineString([(-1,5),(11,5)])],crs=32643)
    gates=gpd.GeoDataFrame({'access':['yes'],'foot':['no']},geometry=[Point(0,5)],crs=32643)
    assert not classify_parks(p,paths,gates).provisional_eligible.any()

def test_same_destination_comparator_excludes_other_public_park():
    parks=gpd.GeoDataFrame({'park_id':['public','probable'],'access_status':['public','unknown']},geometry=[box(0,0,10,10),box(1000,0,1010,10)],crs=32643)
    demand=gpd.GeoDataFrame(geometry=[Point(5,5),Point(1005,5)],crs=32643)
    entrances=pd.DataFrame({'park_id':['probable']})
    flags,ids=matched_euclidean(demand,parks,entrances,100)
    assert ids=={'probable'} and flags.tolist()==[False,True]

def test_touching_regions_not_merged_by_unrelated_overlap():
    boundary=gpd.GeoDataFrame(geometry=[box(0,0,100,100)],crs=32643)
    land=gpd.GeoDataFrame(geometry=[box(0,0,10,10),box(10,0,20,10),box(30,0,50,20),box(35,5,40,10)],crs=32643)
    empty=gpd.GeoDataFrame(geometry=[],crs=32643)
    result=generate(land,empty,boundary,min_area=50,min_compactness=0)
    assert len(result)==3 and sorted(result.area_m2)==[100,100,400]

def test_population_fractional_final_row_is_retained(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    path=tmp_path/'fringe.tif'
    with rasterio.open(path,'w',driver='GTiff',width=1,height=2,count=1,dtype='float32',crs=32643,transform=from_origin(0,200,100,100),nodata=-9999) as ds:ds.write(np.array([[100],[100]],dtype='float32'),1)
    boundary=gpd.GeoDataFrame(geometry=[box(0,80,100,200)],crs=32643)
    demand,_=demand_from_raster(path,boundary)
    assert set(demand.cell_id)=={'r0_c0','r1_c0'} and demand.population.sum()==120
