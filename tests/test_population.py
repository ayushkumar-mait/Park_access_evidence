import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box
from src.population.population_analysis import demand_from_raster,coverage_statistics,ward_statistics
from src.accessibility.walking_accessibility import analyze

def test_conservation(raster_writer,boundary):
    p=raster_writer('pop.tif',np.array([[10,20],[30,40]],dtype='float32'))
    d,stats=demand_from_raster(p,boundary)
    assert d.population.sum()==100 and stats['total_population']==100
    assert d.cell_id.is_unique

def test_partial_cell(raster_writer):
    p=raster_writer('pop.tif',np.array([[100,0],[0,0]],dtype='float32'))
    boundary=gpd.GeoDataFrame(geometry=[box(780000,1431000,780500,1432000)],crs=32643)
    d,_=demand_from_raster(p,boundary)
    assert d.population.sum()==pytest.approx(50)

def test_nodata(raster_writer,boundary):
    p=raster_writer('pop.tif',np.array([[10,-9999],[0,5]],dtype='float32'))
    d,stats=demand_from_raster(p,boundary)
    assert d.population.sum()==15 and stats['nodata_boundary_cells']==1

def test_negative_rejected(raster_writer,boundary):
    p=raster_writer('pop.tif',np.array([[10,-1],[0,5]],dtype='float32'))
    with pytest.raises(ValueError):demand_from_raster(p,boundary)

def test_density_units(raster_writer,boundary):
    p=raster_writer('pop.tif',np.array([[10,20],[30,40]],dtype='float32'))
    d,_=demand_from_raster(p,boundary,units='people_per_km2')
    assert d.population.sum()==100

def test_no_coverage_double_count(network,demand,entrances):
    d=analyze(demand,network,entrances,100,[500,1000]);stats=coverage_statistics(d,[500,1000])
    assert stats.served_population.tolist()==[10,30]
    assert (stats.served_population+stats.underserved_population==60).all()
    with pytest.raises(ValueError,match='Duplicate'):coverage_statistics(__import__('pandas').concat([d,d]),[500])

def test_overlapping_wards_rejected(network,demand,entrances,boundary):
    d=analyze(demand,network,entrances,100,[500])
    wards=gpd.GeoDataFrame({'ward_id':['a','b']},geometry=[boundary.geometry.iloc[0]]*2,crs=32643)
    with pytest.raises(ValueError,match='Overlapping'):ward_statistics(d,wards,500)
