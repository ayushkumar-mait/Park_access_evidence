import geopandas as gpd
import pytest
from shapely.geometry import Point,Polygon,box
from src.data.validation import validate_boundary,validate_within,clean_vector
from src.config import load_config

def test_actual_boundary():
    cfg=load_config();g=gpd.read_file(cfg['_root']/cfg['study_area']['boundary'])
    assert not validate_boundary(g,cfg['study_area']['geographic_bounds']).empty

def test_delhi_rejected():
    frame=gpd.GeoDataFrame(geometry=[box(77.1,28.4,77.2,28.5)],crs=4326)
    with pytest.raises(ValueError,match='Bengaluru'):validate_boundary(frame,[77,12.4,78.2,13.5])

def test_empty_rejected():
    with pytest.raises(ValueError):validate_boundary(gpd.GeoDataFrame(geometry=[],crs=4326),[77,12,78,14])

def test_missing_crs_rejected():
    with pytest.raises(ValueError,match='CRS'):clean_vector(gpd.GeoDataFrame(geometry=[box(0,0,1,1)]))

def test_polygon_repair():
    frame=gpd.GeoDataFrame(geometry=[Polygon([(0,0),(1,1),(0,1),(1,0),(0,0)])],crs=32643)
    assert clean_vector(frame,polygons=True).is_valid.all()

def test_distance_and_area(boundary):
    assert boundary.area.sum()==4e6
    assert Point(780000,1430000).distance(Point(780100,1430000))==100

def test_within_boundary(boundary):
    with pytest.raises(ValueError,match='outside'):validate_within(gpd.GeoDataFrame(geometry=[Point(0,0)],crs=32643),boundary)

def test_deduplicate():
    g=box(0,0,1,1);frame=gpd.GeoDataFrame(geometry=[g,g],crs=32643)
    assert len(clean_vector(frame))==1

def test_metric_config(tmp_path):
    from pathlib import Path
    import yaml
    cfg=load_config();cfg.pop('_root');cfg['study_area']['metric_crs']='EPSG:4326'
    p=tmp_path/'config.yaml';p.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError,match='metres'):load_config(p)
