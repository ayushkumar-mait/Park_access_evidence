import json
import geopandas as gpd
import pandas as pd
from pathlib import Path
from .validation import clean_vector, validate_boundary, checksum
from ..config import resolve

def prepare(cfg):
    boundary = validate_boundary(gpd.read_file(resolve(cfg,'boundary')), cfg['study_area']['geographic_bounds']).to_crs(cfg['study_area']['metric_crs'])
    parks = clean_vector(gpd.read_file(resolve(cfg,'parks')), boundary, polygons=True)
    from ..accessibility.park_access import classify_parks,retain_legacy_geometry,stable_park_ids
    legacy_path=cfg['paths'].get('legacy_parks')
    if legacy_path and (cfg['_root']/legacy_path).exists() and resolve(cfg,'parks')!=(cfg['_root']/legacy_path):
        parks=retain_legacy_geometry(parks,gpd.read_file(cfg['_root']/legacy_path),boundary)
    paths=None;mapped=None
    if resolve(cfg,'entrances').exists():mapped=gpd.read_file(resolve(cfg,'entrances')).to_crs(boundary.crs)
    # Access evidence uses mapped pedestrian edges from the same source snapshot.
    walk_edges=cfg['_root']/'data/processed/walkable_edges.parquet'
    if walk_edges.exists():paths=gpd.read_parquet(walk_edges).to_crs(boundary.crs)
    parks=classify_parks(parks,paths,mapped)
    parks['park_id']=stable_park_ids(parks)
    residential = clean_vector(gpd.read_file(resolve(cfg,'residential')), boundary, polygons=True)
    field = 'landuse' if 'landuse' in residential else 'fclass'
    residential = residential[residential[field].eq('residential')].copy()
    provenance = []
    for key in ['boundary','parks','residential','network','population','landcover','obstacles','restrictions','wards','parcels','landsat_manifest']:
        p = resolve(cfg,key)
        provenance.append({'dataset':key,'path':str(p.relative_to(cfg['_root'])),'available':p.exists(),
                           'sha256': checksum(p) if p.exists() else None})
    return boundary, parks, residential, provenance

def export_vector(frame, path, boundary=None):
    from .validation import validate_within
    if boundary is not None: validate_within(frame,boundary)
    path = Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    # GeoJSON empty collections remain readable and explicitly carry CRS by convention.
    if path.suffix == '.geojson':
        out=frame.to_crs(4326).copy()
        import numpy as np
        for col in out.select_dtypes(include='number').columns:
            out[col]=out[col].replace([np.inf,-np.inf],np.nan)
        path.write_text(out.to_json(drop_id=True,na='null'))
    else:
        out = frame.copy()
        for col in out.columns:
            if col != out.geometry.name and out[col].dtype == object:
                out[col] = out[col].map(lambda v: json.dumps(v) if isinstance(v,(list,dict,tuple)) else v)
        out.to_file(path, driver='GPKG', layer=path.stem)
