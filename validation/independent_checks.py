from pathlib import Path
import json,time,hashlib,warnings
import numpy as np,pandas as pd,geopandas as gpd,rasterio,shapely
import rasterio.features
from pyproj import Transformer
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra,connected_components
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parents[1];A=R/'output/reports/completion_evidence';out={};t=time.monotonic()
def save(k,v):
 out[k]=v;(A/'independent_calculations.json').write_text(json.dumps(out,indent=2,default=lambda x:x.item() if hasattr(x,'item') else str(x)));print(k,time.monotonic()-t,flush=True)
b=gpd.read_file(R/'data/processed/bangalore_boundary.geojson').to_crs(32643);area=b.geometry.union_all()
save('boundary',{'crs':str(b.crs),'area_km2':area.area/1e6,'bounds4326':b.to_crs(4326).total_bounds.tolist(),'valid':bool(b.is_valid.all())})
d=pd.read_parquet(R/'output/tables/demand.parquet');rc=d.cell_id.str.extract(r'r(\d+)_c(\d+)').astype(int).to_numpy()
# Independently visit the entire raster, vectorize projected native-cell polygons,
# and apply district fractions, rather than calling demand_from_raster or using its cache.
with rasterio.open(R/'data/raw/population.tif') as ds:
 vals=ds.read(1,masked=True);rr,cc=np.where((~np.ma.getmaskarray(vals))&(vals.data>0));total=0.;id_counts={};maxfraction=0.
 tr=Transformer.from_crs(ds.crs,32643,always_xy=True)
 for start in range(0,len(rr),25000):
  rs=rr[start:start+25000];cs=cc[start:start+25000]
  x0,y0=ds.transform*(cs,rs);x1,y1=ds.transform*(cs+1,rs+1)
  native=shapely.box(x0,y1,x1,y0);poly=shapely.transform(native,tr.transform,interleaved=False)
  shapely.prepare(area)
  inside=shapely.covers(area,poly);touch=shapely.intersects(area,poly)&~inside
  fractions=inside.astype(float)
  fractions[touch]=shapely.area(shapely.intersection(poly[touch],area))/shapely.area(poly[touch])
  counts=vals.data[rs,cs].astype(float)*fractions;total+=counts.sum()
  for r,c,pop in zip(rs,cs,counts):
   if pop>0:id_counts[f'r{r}_c{c}']=float(pop)
 expected=d.cell_id.map(id_counts).to_numpy();diff=np.abs(expected-d.population.to_numpy())
 save('population',{'total_independent':total,'stored_total':float(d.population.sum()),'positive_intersecting_cells':len(id_counts),'stored_cells':len(d),'unique_ids':not bool(d.cell_id.duplicated().any()),'max_cell_difference':float(np.nanmax(diff)),'unmatched_ids':int(np.isnan(expected).sum()),'crs':str(ds.crs),'nodata':ds.nodata,'raster_shape':vals.shape,'resolution':ds.res})
park=gpd.read_file(R/'output/vector/existing_green_spaces.gpkg');save('park_counts',{'classes':park.access_status.value_counts().to_dict(),'strict':int(park.strict_eligible.sum()),'provisional':int(park.provisional_eligible.sum()),'unknown_routed_eligible':int((park.access_status.eq('unknown')&park.provisional_eligible).sum()),'strict_unknown':int((park.access_status.eq('unknown')&park.strict_eligible).sum()),'public_with_foot_denied':int((park.access_status.eq('public')&park.foot.isin(['no','private'])).sum())})
meta=json.loads((R/'data/cache/network_raw/network.json').read_text());P=R/'data/cache/network_raw'
nodes=pd.concat([pd.read_parquet(P/p) for p in meta['nodes_files']],ignore_index=True)
edges=pd.concat([pd.read_parquet(P/p,columns=['u','v','length','highway','foot','access','bridge','tunnel']) for p in meta['edge_files']],ignore_index=True)
idx=pd.Index(nodes.osmid);u=idx.get_indexer(edges.u);v=idx.get_indexer(edges.v);w=edges.length.to_numpy(float)
order=np.lexsort((v,u));su=u[order];sv=v[order];sw=w[order];starts=np.r_[0,np.where((su[1:]!=su[:-1])|(sv[1:]!=sv[:-1]))[0]+1];weights=np.minimum.reduceat(sw,starts)
g=csr_matrix((weights,(su[starts],sv[starts])),shape=(len(nodes),len(nodes)));component_count,labels=connected_components(g,directed=True,connection='weak')
xy=nodes[['x','y']].to_numpy();chord=np.linalg.norm(xy[u]-xy[v],axis=1)
save('graph',{'nodes':len(nodes),'edges':len(edges),'missing_endpoints':int((u<0).sum()+(v<0).sum()),'duplicate_node_ids':int(nodes.osmid.duplicated().sum()),'weak_components':component_count,'largest_component':int(np.bincount(labels).max()),'nonpositive_or_nonfinite_lengths':int(((w<=0)|~np.isfinite(w)).sum()),'max_edge_chord_error_m':float(np.abs(w-chord).max()),'denied_foot_edges':int(edges.foot.isin(['no','private','customers','permit','members']).sum()),'access_denied_without_foot_override':int((edges.access.isin(['no','private','customers','permit','members'])&~edges.foot.isin(['yes','public','designated','permissive'])).sum()),'highway_counts':edges.highway.value_counts().to_dict()})
# Reference super-source SciPy CSR shortest paths, independent of project heap code.
coverage=[]
for scenario in ['strict','provisional']:
 ent=gpd.read_file(R/f'output/vector/park_entrances_{scenario}.gpkg');frame=gpd.read_file(R/f'output/vector/walking_accessibility_{scenario}.gpkg')
 en=idx.get_indexer(ent.node.astype('int64'));dummy=len(nodes)
 coo=g.T.tocoo();src=csr_matrix((np.r_[coo.data,ent.connection_m.to_numpy()],(np.r_[coo.row,np.repeat(dummy,len(ent))],np.r_[coo.col,en])),shape=(dummy+1,dummy+1))
 # avoid duplicate source entries being summed by using each node's minimum connector
 if ent.node.duplicated().any():
  mins=ent.groupby('node').connection_m.min();src=csr_matrix((np.r_[coo.data,mins.to_numpy()],(np.r_[coo.row,np.repeat(dummy,len(mins))],np.r_[coo.col,idx.get_indexer(mins.index.astype('int64'))])),shape=(dummy+1,dummy+1))
 dist=dijkstra(src,directed=True,indices=dummy);dn=idx.get_indexer(pd.to_numeric(frame.network_node,errors='coerce').fillna(-1).astype('int64'))
 ref=np.full(len(frame),np.inf);ok=dn>=0;ref[ok]=dist[dn[ok]]+frame.connection_m.to_numpy()[ok]
 stored=frame.walking_distance_m.to_numpy();finite=np.isfinite(stored)&np.isfinite(ref)
 rows=[]
 for threshold in [500,800,1000]:
  pop=float(frame.loc[ref<=threshold,'population'].sum());rows.append({'threshold_m':threshold,'served_population':pop,'percent':100*pop/total})
 geomdist=np.linalg.norm(np.column_stack([frame.geometry.x,frame.geometry.y])[ok]-xy[dn[ok]],axis=1)
 coverage.append({'scenario':scenario,'entrances':len(ent),'missing_entrance_nodes':int((en<0).sum()),'max_distance_error_m':float(np.max(np.abs(stored[finite]-ref[finite]))) if finite.any() else None,'finite_status_mismatches':int((np.isfinite(stored)!=np.isfinite(ref)).sum()),'max_connector_geometry_error_m':float(np.max(np.abs(geomdist-frame.connection_m.to_numpy()[ok]))),'thresholds':rows})
 del src,coo,frame,dist
save('reference_accessibility',coverage)
land=gpd.read_file(R/'output/vector/candidate_land.gpkg');rank=pd.read_csv(R/'output/tables/ranked_candidates.csv');sel=pd.read_csv(R/'output/tables/selected_sites.csv');physical=gpd.read_file(R/'output/vector/selected_sites.gpkg');cover=json.loads((R/'output/tables/candidate_coverage.json').read_text());under=d[d.walking_distance_m>800];popmap=under.set_index('cell_id').population.to_dict();covered=set();records=[]
for row in sel.itertuples():
 ids=set(cover[row.candidate_id]);extra=ids-covered;gain=sum(popmap[i] for i in sorted(extra));covered|=ids
 records.append({'id':row.candidate_id,'latitude':row.latitude,'longitude':row.longitude,'independent_new_people':gain,'reported_new_people':row.newly_served_population,'cumulative':sum(popmap[i] for i in covered),'legal_status':row.legal_status})
# Independent greedy loop: choose actual highest marginal gain, score then ID; no project selector.
remaining=rank.set_index('candidate_id').to_dict('index');seen=set();used=set();chosen=[]
for step in range(10):
 options=[]
 for cid,rec in remaining.items():
  if rec['site_group_id'] in used:continue
  gain=sum(popmap[i] for i in sorted(set(cover[cid])-seen));options.append((gain,rec['suitability_score'],cid))
 best=max(options);chosen.append(best[2]);seen.update(cover[best[2]]);used.add(remaining[best[2]]['site_group_id'])
scorevals=sum(rank[c]*weight for c,weight in {'population':.3,'deficit':.25,'feasibility':.2,'heat':.15,'connectivity':.1}.items())
save('candidates_and_selection',{'feasible_count':len(land),'parent_groups':int(land.site_group_id.nunique()),'ranked_count':len(rank),'min_area':float(land.area.min()),'max_area_field_difference':float(abs(land.area-land.area_m2).max()),'max_compactness_difference':float(abs(4*np.pi*land.area/land.length**2-land.compactness).max()),'min_compactness':float(land.compactness.min()),'candidate_valid':bool(land.is_valid.all()),'duplicate_ids':int(land.candidate_id.duplicated().sum()),'selected_distinct_groups':int(sel.site_group_id.nunique()),'weighted_score_max_difference':float(abs(scorevals-rank.suitability_score).max()),'greedy_ids_match':chosen==sel.candidate_id.tolist(),'additional_unique_people':sum(popmap[i] for i in covered),'unique_newly_served_cells':len(covered),'before_percent':100*d.loc[d.walking_distance_m<=800,'population'].sum()/total,'after_percent':100*(d.loc[d.walking_distance_m<=800,'population'].sum()+sum(popmap[i] for i in covered))/total,'rows':records})
# Independent full-CSR reference routing for each selected + ten deterministically sampled candidates.
chosenrows=pd.concat([sel,rank.iloc[np.linspace(0,len(rank)-1,10,dtype=int)]]).drop_duplicates('candidate_id');samples=[];originidx=idx.get_indexer(pd.to_numeric(under.network_node,errors='coerce').fillna(-1).astype('int64'));originvalid=originidx>=0
for row in chosenrows.itertuples():
 ni=idx.get_indexer([int(row.network_node)])[0];dist=dijkstra(g.T.tocsr(),directed=True,indices=ni,limit=800)
 costs=np.full(len(under),np.inf);costs[originvalid]=dist[originidx[originvalid]]+under.connection_m.to_numpy()[originvalid]+row.connection_m
 expected=set(under.loc[costs<=800,'cell_id']);stored=set(cover[row.candidate_id]);samples.append({'id':row.candidate_id,'reference_cells':len(expected),'stored_cells':len(stored),'symmetric_difference':len(expected^stored)})
save('candidate_reference_paths',samples)
# All feasible geometries checked against actual exclusions with spatial index per feature.
ex=gpd.read_file(R/'output/vector/land_exclusions.gpkg');maximum=0.;bad=[]
for r in land.itertuples():
 inds=ex.sindex.query(r.geometry,predicate='intersects');overlap=float(shapely.area(shapely.intersection(ex.geometry.to_numpy()[inds],r.geometry)).sum()) if len(inds) else 0.
 maximum=max(maximum,overlap)
 if overlap>.01:bad.append({'id':r.candidate_id,'overlap_m2':overlap})
save('hard_exclusions',{'features':len(ex),'categories':ex.kind.value_counts().to_dict(),'invalid':int((~ex.is_valid).sum()),'all_feasible_checked':len(land),'max_overlap_m2':maximum,'failed':bad[:30],'fail_count':len(bad)})
del ex
# Independent thermal QA+conversion+median for every raster cell.
manifest=json.loads((R/'data/raw/landsat_scenes.json').read_text());temps=[]
for s in manifest['scenes']:
 bands=[]
 for key in ['st_b10','qa_pixel','qa_radsat','st_qa']:
  with rasterio.open(R/'data/raw'/s[key]) as ds:bands.append(ds.read(1,masked=True).astype('int32'))
 dn,qa,sat,unc=bands;valid=(~np.ma.getmaskarray(dn))&(dn.data>0)&((qa.filled(65535)&63)==0)&(sat.filled(65535)==0)&(unc.filled(65535).astype(float)*.01<=3)
 temps.append(np.where(valid,dn.data.astype(float)*.00341802-124.15,np.nan).astype('float32'))
with warnings.catch_warnings():
 warnings.simplefilter('ignore');expected=np.nanmedian(np.stack(temps),axis=0)
with rasterio.open(R/'output/raster/land_surface_temperature.tif') as ds:
 arr=ds.read(1,masked=True);observed=arr.filled(np.nan);mask=rasterio.features.geometry_mask(b.to_crs(ds.crs).geometry,arr.shape,ds.transform,invert=True);good=np.isfinite(expected)&np.isfinite(observed)
 save('thermal',{'scene_dates':[s['datetime'] for s in manifest['scenes']],'shape':arr.shape,'mask_differences':int((np.isfinite(expected)!=np.isfinite(observed)).sum()),'max_conversion_median_error_c':float(np.max(abs(expected[good]-observed[good]))),'valid_study_fraction':float((mask&~np.ma.getmaskarray(arr)).sum()/mask.sum()),'min_c':float(arr.min()),'mean_c':float(arr.compressed().mean(dtype=float)),'max_c':float(arr.max()),'crs':str(ds.crs),'grid_m':ds.res})
# Categorical input values and metadata.
with rasterio.open(R/'data/raw/landcover.tif') as ds:
 values=ds.read(1,masked=True);unique,counts=np.unique(values.compressed(),return_counts=True);save('worldcover',{'crs':str(ds.crs),'shape':values.shape,'classes':{int(k):int(v) for k,v in zip(unique,counts)},'resolution':ds.res,'nodata':ds.nodata})
print('DONE',flush=True)
