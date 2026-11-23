"""Source-backed access classes plus separately labelled provisional eligibility."""
import json
import geopandas as gpd
import pandas as pd
from ..data.validation import clean_vector

PUBLIC={'yes','public','designated'}
RESTRICTED={'no','customers','permit','members','agricultural','forestry'}
DENIED=RESTRICTED|{'private'}

def text(value):return '' if pd.isna(value) else str(value).strip().lower()

def pedestrian_allowed(record):
    """Explicit foot restrictions override general access for any mapped feature."""
    foot=text(record.get('foot'));access=text(record.get('access'))
    if foot in DENIED:return False
    if foot in PUBLIC|{'permissive'}:return True
    return access not in DENIED


def stable_park_ids(parks):
    """Source-qualified geometry identity, independent of input row/index order.

    Geometry edits deliberately require revalidating previously attributed gates.
    Never attach a legacy numeric ID to an OSM namespace by inference.
    """
    import hashlib
    ids=[]
    for row in parks.to_dict('records'):
        geometry=hashlib.sha256(row['geometry'].normalize().wkb).hexdigest()[:20]
        source=text(row.get('osm_id')).replace('/','_').replace(':','_')
        ids.append('park_'+source+'_'+geometry if source else 'park_geometry_'+geometry)
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate stable park identity; deduplicate source geometry first')
    return ids


def classify_parks(parks,paths=None,mapped_entrances=None):
    out=parks.copy();rows=[]
    path_index=paths.sindex if paths is not None and not paths.empty else None
    entrance_index=mapped_entrances.sindex if mapped_entrances is not None and not mapped_entrances.empty else None
    for r in out.to_dict('records'):
        access=text(r.get('access'));leisure=text(r.get('leisure',r.get('fclass')));amenity=text(r.get('amenity'))
        status='unknown';reason='No explicit public access evidence';strict=False;probable=False
        if text(r.get('foot')) in DENIED:
            status='private' if text(r.get('foot'))=='private' else 'restricted';reason='Explicit OSM foot='+text(r.get('foot'))
        elif access=='private':status='private';reason='Explicit OSM access=private'
        elif access in RESTRICTED:status='restricted';reason='Explicit OSM access='+access
        elif leisure in {'golf_course','nature_reserve'} or amenity in {'school','college','university','hospital','prison'}:
            status='restricted';reason='Institutional, golf or ecological land; not a general public park'
        elif text(r.get('municipal_public')) in {'yes','true','1'} and text(r.get('verification_source')):
            status='public';strict=True;reason='Evidence-backed municipal public-park record: '+str(r['verification_source'])
        elif access in PUBLIC:
            status='public';strict=True;reason='Explicit OSM access='+access+'; source evidence, field confirmation pending'
        elif access=='permissive':
            status='public';probable=True;reason='OSM permissive access is revocable; provisional scenario only'
        elif leisure in {'park','playground','garden'}:
            # A park label alone is never sufficient. Two independent mapped
            # access signals support a *probable*, still unknown-access case.
            geom=r['geometry'];near_path=False;near_gate=False
            if path_index is not None:
                idx=path_index.query(geom.buffer(15),predicate='intersects')
                near_path=any(paths.geometry.iloc[i].intersects(geom.boundary) for i in idx)
            if entrance_index is not None:
                idx=entrance_index.query(geom.boundary.buffer(15),predicate='intersects')
                for i in idx:
                    gate=mapped_entrances.iloc[i]
                    if pedestrian_allowed(gate):near_gate=True;break
            if near_path and near_gate:
                probable=True;reason='Park polygon + mapped walkable boundary crossing + mapped gate; public access remains unverified'
        rows.append({'access_status':status,'access_evidence':reason,'strict_eligible':strict,
                     'probable_access':probable,'provisional_eligible':strict or probable,
                     'access_field_verification':'not_performed'})
    if not rows:
        for col in ['access_status','access_evidence','access_field_verification']:out[col]=pd.Series(dtype='str')
        for col in ['strict_eligible','probable_access','provisional_eligible']:out[col]=pd.Series(dtype='bool')
    else:
        for col in rows[0]:out[col]=[r[col] for r in rows]
    return out

def retain_legacy_geometry(current,legacy,boundary):
    """Keep unmatched valid original polygons as unknown; current tags stay current.

    Never transfer tags on numeric ID alone: way/relation IDs have separate spaces.
    """
    old=clean_vector(legacy,boundary,polygons=True);keep=[]
    for geom in old.geometry:
        idx=current.sindex.query(geom,predicate='intersects') if len(current) else []
        represented=False
        for i in idx:
            other=current.geometry.iloc[i]
            if min(geom.area,other.area)>0 and geom.intersection(other).area/min(geom.area,other.area)>=.8:
                represented=True;break
        keep.append(not represented)
    old=old.loc[keep].copy()
    old['source_url']='supplied original ZIP; OSM-derived snapshot date unknown'
    old['legacy_geometry']=True
    current=current.copy();current['legacy_geometry']=False
    merged=gpd.GeoDataFrame(pd.concat([current,old],ignore_index=True),crs=current.crs)
    return clean_vector(merged,boundary,polygons=True)
