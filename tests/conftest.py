"""Synthetic fixtures are test-only; never exported as Bengaluru findings."""
import geopandas as gpd
import networkx as nx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point,box
from src.accessibility.pedestrian_network import Network

@pytest.fixture
def boundary():return gpd.GeoDataFrame(geometry=[box(780000,1430000,782000,1432000)],crs=32643)
@pytest.fixture
def network():
    g=nx.MultiDiGraph(crs='EPSG:32643')
    for n,x in [(1,780100),(2,780500),(3,781000),(4,781900)]:g.add_node(n,x=x,y=1430500)
    g.add_edge(1,2,length=400);g.add_edge(2,1,length=400)
    g.add_edge(2,3,length=500);g.add_edge(3,2,length=500)
    return Network(g)
@pytest.fixture
def demand():
    return gpd.GeoDataFrame({'cell_id':['a','b','c'],'population':[10.,20.,30.]},geometry=[Point(780100,1430500),Point(781000,1430500),Point(781900,1430500)],crs=32643)
@pytest.fixture
def entrances():
    return gpd.GeoDataFrame({'park_id':['p'],'node':['1'],'connection_m':[10.],'verification':['estimated_unverified']},geometry=[Point(780100,1430510)],crs=32643)
@pytest.fixture
def raster_writer(tmp_path):
    def write(name,array,transform=None,crs='EPSG:32643',nodata=-9999):
        path=tmp_path/name
        with rasterio.open(path,'w',driver='GTiff',height=array.shape[0],width=array.shape[1],count=1,dtype=array.dtype,
            crs=crs,transform=transform or from_origin(780000,1432000,1000,1000),nodata=nodata) as ds:ds.write(array,1)
        return path
    return write
