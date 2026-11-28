import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box,LineString
from src.land.candidate_generation import generate
from src.land.exclusions import exclusion_layer
from src.land.land_cover import open_land
from src.heat.heat_analysis import temperature_celsius
from src.suitability.scoring import normalize,score,ahp
from src.suitability.sensitivity import sensitivity
from src.suitability.optimization import select_sites

def test_land_exclusions(boundary):
    land=gpd.GeoDataFrame(geometry=[box(780000,1430000,782000,1432000)],crs=32643)
    obstacles=gpd.GeoDataFrame({'kind':['building','water']},geometry=[box(780000,1430000,781000,1431000),box(781000,1431000,782000,1432000)],crs=32643)
    parks=gpd.GeoDataFrame(geometry=[],crs=32643)
    exclusions=exclusion_layer(parks,obstacles,boundary)
    out=generate(land,exclusions,boundary,min_area=100)
    assert not out.empty
    assert sum(g.intersection(exclusions.geometry.union_all()).area for g in out.geometry)==0
    assert out.legal_status.eq('Legal availability unverified').all()
    assert (out.area_m2>=100).all()

def test_candidate_size(boundary):
    land=gpd.GeoDataFrame(geometry=[box(780000,1430000,780010,1430010)],crs=32643)
    ex=gpd.GeoDataFrame(geometry=[],crs=32643)
    assert generate(land,ex,boundary,min_area=1000).empty

def test_landcover_categories(raster_writer,boundary):
    p=raster_writer('cover.tif',np.array([[30,50],[60,80]],dtype='uint8'),nodata=0)
    out=open_land(p,boundary,[30,60],resolution=1000)
    assert out.area.sum()==pytest.approx(2e6)

def test_landsat_scale():
    t=temperature_celsius(np.array([45000]),np.array([0]),np.array([0]),np.array([100]))
    assert t[0]==pytest.approx(45000*.00341802+149-273.15)

@pytest.mark.parametrize('bit',[0,1,2,3,4,5])
def test_landsat_cloud_masks(bit):
    assert np.isnan(temperature_celsius([45000],[1<<bit],[0],[100])[0])

def test_landsat_uncertainty_and_fill():
    assert np.isnan(temperature_celsius([45000,0],[0,0],[0,0],[201,0])).all()

def sample():
    return pd.DataFrame({'candidate_id':['x','y','z'],'physical_status':['passed_mapped_constraints']*3,
      'population':[1,.5,0],'deficit':[0,.5,1],'feasibility':[1,1,1],'heat':[0,1,0],
      'connectivity':[1,.5,0],'suitability_score':[.8,.7,.6]})

def test_normalization():
    assert np.allclose(normalize([2,4,6]),[0,.5,1])
    assert np.all(normalize([5,5])==0)
    with pytest.raises(ValueError):normalize([np.nan])

def test_weight_validation():
    with pytest.raises(ValueError):score(sample(),{'population':1})

def test_excluded_cannot_rank():
    f=sample();f.loc[0,'physical_status']='excluded'
    with pytest.raises(ValueError):score(f,dict.fromkeys(['population','deficit','feasibility','heat','connectivity'],.2))

def test_sensitivity():
    weights=dict.fromkeys(['population','deficit','feasibility','heat','connectivity'],.2)
    table,spread,corr=sensitivity(sample(),{'balanced':weights,'same':weights})
    assert len(table)==6 and spread.rank_range.max()==0

def test_greedy_no_duplicate_benefits():
    coverage={'x':{'a','b'},'y':{'b','c'},'z':{'c'}}
    chosen,covered=select_sites(sample(),coverage,{'a':10,'b':20,'c':30},10)
    assert len(chosen)==2 and covered=={'a','b','c'}
    assert chosen.newly_served_population.sum()==60
    assert chosen.cumulative_population_benefit.iloc[-1]==60

def test_greedy_count_limit():
    chosen,_=select_sites(sample(),{'x':{'a'},'y':{'b'},'z':{'c'}},{'a':1,'b':2,'c':3},1)
    assert len(chosen)==1 and chosen.iloc[0].candidate_id=='z'

def test_ahp():
    w,cr=ahp(np.ones((5,5)));assert np.allclose(w,.2) and abs(cr)<1e-8
    with pytest.raises(ValueError):ahp([[1,2,3],[1,1,1],[1,1,1]])

def test_buffered_exclusions_stay_within_boundary(boundary):
    from src.data.validation import validate_within
    parks=gpd.GeoDataFrame(geometry=[],crs=32643)
    obstacles=gpd.GeoDataFrame({'kind':['road']},geometry=[LineString([(780000,1430000),(782000,1430000)])],crs=32643)
    exclusions=exclusion_layer(parks,obstacles,boundary)
    validate_within(exclusions,boundary)

def test_heat_sample_nodata(raster_writer):
    from src.heat.heat_analysis import sample_heat
    from shapely.geometry import Point
    p=raster_writer('heat.tif',np.array([[-9999,30],[31,32]],dtype='float32'))
    points=gpd.GeoDataFrame(geometry=[Point(780500,1431500),Point(781500,1431500)],crs=32643)
    assert np.isnan(sample_heat(p,points)[0]) and sample_heat(p,points)[1]==30

def test_unverified_parcel_cannot_update_legal_status(boundary):
    land=gpd.GeoDataFrame(geometry=boundary.geometry,crs=boundary.crs)
    exclusions=gpd.GeoDataFrame(geometry=[],crs=boundary.crs)
    parcels=gpd.GeoDataFrame({'planning_status':['compatible'],'ownership_status':['public'],'legal_status':['verified'],
         'verification_source':[None],'verified_date':['2025-01-01']},geometry=boundary.geometry,crs=boundary.crs)
    out=generate(land,exclusions,boundary,parcels=parcels)
    assert out.legal_status.eq('Legal availability unverified').all()

def test_selection_rejects_excluded():
    f=sample();f.loc[0,'physical_status']='excluded'
    with pytest.raises(ValueError,match='Excluded'):select_sites(f,{}, {},1)

def test_clipped_quality_preserves_valid_zero(raster_writer,boundary,tmp_path):
    import rasterio
    from src.data.download import clip_raster
    source=raster_writer('qa_source.tif',np.zeros((2,2),dtype='uint16'),nodata=None)
    dest=tmp_path/'qa_clip.tif'
    clip_raster(str(source),boundary,dest,nodata_override=65535)
    with rasterio.open(dest) as ds:
        a=ds.read(1,masked=True)
        assert a.count()==4 and (a.compressed()==0).all()
