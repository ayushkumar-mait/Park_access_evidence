import geopandas as gpd
import pandas as pd
from shapely.ops import nearest_points
from .park_access import text,pedestrian_allowed

def entrances(parks,network,mapped=None,tolerance=15,max_snap=100,allow_estimated=True,scenario='provisional'):
    if scenario not in {'strict','provisional'}:raise ValueError('Unknown access scenario')
    rows=[];flag='strict_eligible' if scenario=='strict' else 'provisional_eligible'
    public=parks[parks[flag].astype(bool)] if flag in parks else parks[parks.access_status.eq('public')]
    edges=network.edges()
    if mapped is not None:
        mapped=mapped.to_crs(parks.crs)
        if 'park_id' in mapped:
            identified=mapped.park_id.dropna().astype(str)
            unknown=set(identified)-set(parks.park_id.astype(str))
            if unknown:raise ValueError('Entrance references unknown/stale park IDs; migrate and revalidate manual evidence: '+', '.join(sorted(unknown)[:5]))
    for park in public.itertuples():
        points=[]
        if mapped is not None and not mapped.empty:
            idx=mapped.sindex.query(park.geometry.boundary.buffer(tolerance),predicate='intersects')
            for _,r in mapped.iloc[idx].iterrows():
                if not pedestrian_allowed(r):continue
                manual=text(r.get('verified')) in {'yes','true','1'} and all(text(r.get(k)) for k in ['verified_by','verified_date','verification_source'])
                explicit=text(r.get('access')) in {'yes','public','designated'} or text(r.get('foot')) in {'yes','public','designated'}
                if scenario=='strict' and not (manual or explicit):continue
                status='verified_manual' if manual else ('mapped_explicit_access_unverified_in_field' if explicit else 'mapped_unverified')
                if r.get('park_id') is not None and pd.notna(r.get('park_id')) and str(r.get('park_id'))!=park.park_id:continue
                points.append((r.geometry,status,str(r.get('osm_id','manual')),str(r.get('verification_source',r.get('source_url','OSM')))))
        if not points and allow_estimated and scenario=='provisional':
            idx=edges.sindex.query(park.geometry.buffer(tolerance),predicate='intersects')
            for line in edges.geometry.iloc[idx]:
                intersection=line.intersection(park.geometry.boundary)
                if intersection.geom_type=='Point':points.append((intersection,'estimated_path_crossing_unverified','estimated','OSM path-boundary intersection'))
                elif intersection.geom_type=='MultiPoint':points.extend((p,'estimated_path_crossing_unverified','estimated','OSM path-boundary intersection') for p in intersection.geoms)
            if not points and len(edges):
                i=edges.sindex.nearest(park.geometry,return_all=False)[1][0]
                p,q=nearest_points(park.geometry.boundary,edges.geometry.iloc[i])
                if p.distance(q)<=max_snap:points.append((p,'estimated_nearest_path_unverified','estimated','OSM nearest mapped path'))
        for point,status,source_id,evidence in points:
            frame=gpd.GeoDataFrame(geometry=[point],crs=parks.crs);nodes,dist=network.snap(frame,max_snap)
            if nodes[0] is not None:rows.append({'park_id':park.park_id,'node':str(nodes[0]),'connection_m':float(dist[0]),
                'verification':status,'scenario':scenario,'source_feature':source_id,'evidence':evidence,'geometry':point})
    columns=['park_id','node','connection_m','verification','scenario','source_feature','evidence','geometry']
    return gpd.GeoDataFrame(rows,columns=columns,crs=parks.crs).drop_duplicates(['park_id','node'])
