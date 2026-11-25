"""All feasible candidates are retained; chunks bound work, never the site count."""
import hashlib
import math
import geopandas as gpd
import pandas as pd
from shapely import make_valid

def generate(open_land,exclusions,boundary,min_area=5000,min_compactness=0.05,max_candidates=2000,parcels=None,walk_edges=None,max_road_distance=100,chunk_size=256):
    if min_area<=0 or chunk_size<1:raise ValueError('Invalid area or chunk size')
    # max_candidates is a deprecated call-signature compatibility argument; no cap.
    land=open_land[['geometry']].copy();land.geometry=make_valid(land.geometry.values)
    land=land.explode(index_parts=False).reset_index(drop=True)
    land=land[land.geom_type.eq('Polygon') & ~land.geometry.is_empty].copy()
    land['_key']=land.geometry.normalize().to_wkb();land=land.drop_duplicates('_key').drop(columns='_key')
    # Merge actual overlapping polygons, not arbitrary nearby parcels or road-separated fragments.
    hits=land.sindex.query(land.geometry,predicate='intersects') if len(land) else [[],[]]
    # intersects includes touching sources; merge only pairs with positive area.
    pairs=[(int(a),int(b)) for a,b in zip(*hits) if a<b]
    parent=list(range(len(land)))
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for a,b in pairs:
        if land.geometry.iloc[a].intersection(land.geometry.iloc[b]).area>0:
            ra,rb=find(a),find(b)
            if ra!=rb:parent[rb]=ra
    groups={}
    for i in range(len(land)):groups.setdefault(find(i),[]).append(i)
    if any(len(indices)>1 for indices in groups.values()):
        parts=[]
        for indices in groups.values():
            merged=land.geometry.iloc[indices].union_all()
            parts.extend(list(merged.geoms) if hasattr(merged,'geoms') else [merged])
        land=gpd.GeoDataFrame(geometry=parts,crs=land.crs)
    # Removing obstacles cannot increase area. This excludes only impossible sites.
    land=land[land.area>=min_area].copy()
    rows=[];area=boundary.geometry.union_all();input_regions=len(open_land)
    stats={'input_regions':input_regions,'area_prefilter_regions':len(land),'count_cap_applied':False,'computationally_discarded_candidates':0,'chunk_size':chunk_size}
    for base in range(0,len(land),chunk_size):
        for original in land.geometry.iloc[base:base+chunk_size]:
            geom=original.intersection(area)
            if geom.area<min_area:continue
            group=hashlib.sha256(original.normalize().wkb).hexdigest()[:14]
            if walk_edges is not None and len(walk_edges):
                _,dist=walk_edges.sindex.nearest(geom,return_all=False,return_distance=True)
                if float(dist[0])>max_road_distance:continue
            idx=exclusions.sindex.query(geom,predicate='intersects')
            if len(idx):geom=geom.difference(exclusions.geometry.iloc[idx].union_all())
            parts=list(geom.geoms) if hasattr(geom,'geoms') else [geom]
            for part in parts:
                if part.geom_type!='Polygon' or part.area<min_area:continue
                compact=4*math.pi*part.area/part.length**2
                if compact<min_compactness:continue
                road_distance=None
                if walk_edges is not None and len(walk_edges):
                    _,dist=walk_edges.sindex.nearest(part,return_all=False,return_distance=True);road_distance=float(dist[0])
                    if road_distance>max_road_distance:continue
                candidate_id='site_'+hashlib.sha256(part.normalize().wkb).hexdigest()[:14]
                rows.append({'candidate_id':candidate_id,'site_group_id':group,'area_m2':part.area,'compactness':compact,'road_distance_m':road_distance,
                    'physical_status':'passed_mapped_constraints','planning_status':'unverified','ownership_status':'unverified',
                    'legal_status':'Legal availability unverified','verification_source':None,'verified_date':None,
                    'landcover_confidence':'WorldCover classification; field verification required',
                    'limitations':'OSM exclusions may be incomplete; legal/ownership/access unverified; parent-site fragments share site_group_id','geometry':part})
    columns=['candidate_id','site_group_id','area_m2','compactness','road_distance_m','physical_status','planning_status','ownership_status','legal_status','verification_source','verified_date','landcover_confidence','limitations','geometry']
    out=gpd.GeoDataFrame(rows,columns=columns,crs=boundary.crs)
    out=out.drop_duplicates('candidate_id').sort_values(['area_m2','candidate_id'],ascending=[False,True]).reset_index(drop=True)
    if parcels is not None:
        parcels=parcels.to_crs(out.crs);required={'planning_status','ownership_status','legal_status','verification_source','verified_date'}
        if not required.issubset(parcels):raise ValueError('Parcel verification schema incomplete')
        for i,row in out.iterrows():
            idx=parcels.sindex.query(row.geometry,predicate='intersects');hits=parcels.iloc[idx]
            hits=hits[hits.geometry.covers(row.geometry)]
            if len(hits)==1 and hits.iloc[0][list(required)].notna().all():
                for key in required:out.at[i,key]=hits.iloc[0][key]
    stats.update({'feasible_fragments':len(out),'parent_site_groups':out.site_group_id.nunique(),'network_benefit_candidates':len(out),'heuristic_truncation':False})
    out.attrs['generation_statistics']=stats
    return out
