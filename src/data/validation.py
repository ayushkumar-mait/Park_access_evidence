import hashlib
import geopandas as gpd
import numpy as np
from shapely import make_valid

def checksum(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def clean_vector(frame, boundary=None, polygons=False):
    if frame.crs is None: raise ValueError('Input has no declared CRS')
    out = frame.copy()
    out = out.loc[out.geometry.notna() & ~out.geometry.is_empty].copy()
    invalid=~out.geometry.is_valid
    if invalid.any():out.loc[invalid,'geometry']=make_valid(out.loc[invalid].geometry.values)
    if polygons:
        out = out.explode(index_parts=False).reset_index(drop=True)
        out = out[out.geom_type.isin(['Polygon','MultiPolygon'])].copy()
    if boundary is not None:
        out = out.to_crs(boundary.crs)
        from shapely import prepare,covers,intersection
        area=boundary.geometry.union_all();prepare(area)
        types=set(out.geom_type)
        idx=out.sindex.query(area,predicate='intersects')
        out=out.iloc[idx].copy()
        interior=covers(area,out.geometry.values)
        if (~interior).any():out.loc[~interior,'geometry']=intersection(out.loc[~interior].geometry.values,area)
        out=out[out.geom_type.isin(types)].copy()
    out = out.loc[~out.geometry.is_empty].copy()
    out['_wkb'] = out.geometry.normalize().to_wkb()
    return out.drop_duplicates('_wkb').drop(columns='_wkb').reset_index(drop=True)

def validate_boundary(frame, bounds):
    frame = clean_vector(frame, polygons=True)
    if frame.empty: raise ValueError('Empty study boundary')
    geographic = frame.to_crs(4326)
    x0,y0,x1,y1 = geographic.total_bounds
    w,s,e,n = bounds
    if not (w <= x0 < x1 <= e and s <= y0 < y1 <= n):
        raise ValueError('Boundary is outside configured Bengaluru bounds')
    return frame

def validate_within(frame, boundary):
    if frame.crs is None: raise ValueError('Missing CRS')
    if frame.empty: return
    projected = frame.to_crs(boundary.crs)
    from shapely import prepare,covers
    area=boundary.geometry.union_all().buffer(0.01)
    prepare(area)
    if not covers(area,projected.geometry.values).all():
        raise ValueError('Output geometry outside study area')
    if not projected.is_valid.all(): raise ValueError('Invalid output geometry')

def nonnegative(values):
    v = np.asarray(values, dtype=float)
    if not np.isfinite(v).all() or (v < 0).any(): raise ValueError('Invalid population values')
    return v
