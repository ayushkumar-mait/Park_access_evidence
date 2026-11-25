"""Vectorized mapped exclusions with per-feature provenance and explicit buffers."""
import geopandas as gpd
import numpy as np
import pandas as pd
from ..data.validation import clean_vector

def exclusion_layer(parks,obstacles,boundary,road_buffer=8,rail_buffer=15,restrictions=None):
    if 'kind' not in obstacles:raise ValueError('Obstacles require a kind field')
    valid={'building','road','railway','water','restricted','barrier'}
    if not set(obstacles.kind).issubset(valid):raise ValueError('Unknown obstacle kind')
    obstacles=clean_vector(obstacles,boundary)
    out=obstacles.copy()
    linear=out.kind.isin(['road','railway','barrier'])
    defaults=out.kind.map({'road':road_buffer,'railway':rail_buffer,'barrier':.5}).fillna(0)
    radii=pd.to_numeric(out['buffer_m'],errors='coerce').fillna(defaults) if 'buffer_m' in out else defaults
    if (radii<0).any():raise ValueError('Negative exclusion buffer')
    out.loc[linear,'geometry']=out.loc[linear].geometry.buffer(radii.loc[linear].to_numpy(),resolution=4)
    if not out.geom_type.isin(['Polygon','MultiPolygon']).all():raise ValueError('Building, water and restriction exclusions must be polygons')
    from shapely import prepare,covers,intersection
    area=boundary.geometry.union_all();prepare(area)
    outside=~covers(area,out.geometry.values)
    if outside.any():out.loc[outside,'geometry']=intersection(out.loc[outside].geometry.values,area)
    out=out[~out.geometry.is_empty & out.geom_type.isin(['Polygon','MultiPolygon'])].copy()
    p=parks.copy();p['kind']='existing_green_space'
    parts=[out,p]
    if restrictions is not None:
        r=clean_vector(restrictions,boundary,polygons=True);r['kind']='restricted';parts.append(r)
    combined=gpd.GeoDataFrame(pd.concat(parts,ignore_index=True),crs=boundary.crs)
    columns=[c for c in ['kind','osm_id','source_url','buffer_m','buffer_basis','restriction_basis','legal_verification','geometry'] if c in combined]
    return combined[columns]
