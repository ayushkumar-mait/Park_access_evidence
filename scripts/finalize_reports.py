"""Validate real outputs and write delivery evidence; never change run status."""
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import geopandas as gpd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.config import load_config,resolve
from src.data.preprocessing import export_vector
from src.data.validation import validate_within,checksum
from src.visualization.maps import vector_map,decorate
from src.suitability.scoring import score


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal'])
    args=parser.parse_args();cfg=load_config(args.config,args.study_area);out=resolve(cfg,'output');report=json.loads((out/'reports/run_report.json').read_text())
    if report['status']!='complete' or any(s['status']!='complete' for s in report['stages'].values()):
        raise ValueError('Mandatory pipeline stage incomplete; report actual blockers instead of final success')
    boundary=gpd.read_file(out/'vector/study_boundary.gpkg')
    scenario=report['effective_config']['accessibility'].get('scenario','provisional')
    candidates=gpd.read_file(out/'vector/suitability.gpkg');selected=gpd.read_file(out/'vector/selected_sites.gpkg').sort_values('selection_order')
    validate_within(candidates,boundary);validate_within(selected,boundary)
    if selected.candidate_id.duplicated().any() or selected.site_group_id.duplicated().any():raise ValueError('Selected site/parent groups duplicated')
    if len(selected)>report['effective_config']['model']['top_n']:raise ValueError('Too many selected sites')
    if not np.allclose(candidates.suitability_score,score(candidates,report['effective_config']['model']['weights'])):raise ValueError('Stored scores do not reproduce configured weights')
    if (selected.area_m2<report['effective_config']['land']['min_area_m2']).any():raise ValueError('Selected area below configured size')
    overlaps=[]
    for row in selected.itertuples():
        local=gpd.read_file(out/'vector/land_exclusions.gpkg',bbox=row.geometry.bounds,columns=['kind','geometry'])
        overlap=float(local.geometry.intersection(row.geometry).area.sum()) if len(local) else 0
        overlaps.append(overlap)
        if overlap>.01:raise ValueError('Selected site intersects hard exclusion: '+row.candidate_id)
    demand=pd.read_parquet(out/'tables/demand.parquet');threshold=report['effective_config']['accessibility']['selection_threshold_m']
    under=demand[demand.walking_distance_m>threshold];population=under.set_index('cell_id').population.to_dict()
    coverage=json.loads((out/'tables/candidate_coverage.json').read_text());covered=set();gains=[]
    for row in selected.itertuples():
        additional=set(coverage[row.candidate_id])-covered
        if not additional.issubset(population):raise ValueError('Coverage references already served or unknown residents')
        gain=sum(population[i] for i in sorted(additional));gains.append(gain);covered.update(additional)
        if not np.isclose(gain,row.newly_served_population,atol=1e-5):raise ValueError('Incremental benefit mismatch')
    total=float(demand.population.sum());before=float(demand.loc[demand.walking_distance_m<=threshold,'population'].sum());gain=sum(gains)
    comparison={'scenario':report['metrics']['optimization']['access_scenario'],'threshold_m':threshold,'total_population':total,
        'before_served_population':before,'additional_unique_population':gain,'modelled_after_served_population':before+gain,
        'before_served_percent':100*before/total,'modelled_after_served_percent':100*(before+gain)/total,
        'percentage_point_gain':100*gain/total,'semantics':'Modelled coverage of preliminary parks; not observed construction benefit; legal availability unverified'}
    pd.DataFrame([comparison]).to_csv(out/'tables/before_after_coverage.csv',index=False)
    # Explicit protected-area subset from actual OSM tags, not all restrictions.
    restrictions=gpd.read_file(resolve(cfg,'restrictions')).to_crs(boundary.crs)
    def protected(value):
        tags=json.loads(value) if isinstance(value,str) else {}
        return tags.get('boundary') in {'protected_area','national_park'} or tags.get('leisure')=='nature_reserve'
    protected_layer=restrictions[restrictions.tags_json.map(protected)].copy() if 'tags_json' in restrictions else restrictions.iloc[0:0].copy()
    export_vector(protected_layer,out/'vector/mapped_protected_areas.gpkg',boundary)
    export_vector(protected_layer,out/'vector/mapped_protected_areas.geojson',boundary)
    vector_map(boundary,protected_layer,out/'maps/mapped_protected_areas.png','OSM mapped protected areas — statutory verification incomplete')
    # Ranked location points are derived from the actual candidate table coordinates.
    location_records=candidates.drop(columns='geometry').copy()
    locations=gpd.GeoDataFrame(location_records,geometry=gpd.points_from_xy(location_records.longitude,location_records.latitude),crs=4326).to_crs(boundary.crs)
    export_vector(locations,out/'vector/ranked_candidate_locations.gpkg',boundary)
    export_vector(locations,out/'vector/ranked_candidate_locations.geojson',boundary)
    vector_map(boundary,locations,out/'maps/ranked_candidate_locations.png',f'Ranked candidate locations\n{scenario.title()} access; legal availability unverified','suitability_score')
    points=locations.merge(selected[['candidate_id','selection_order']],on='candidate_id')
    export_vector(points,out/'vector/top10_candidate_locations.gpkg',boundary);export_vector(points,out/'vector/top10_candidate_locations.geojson',boundary)
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    fig,ax=plt.subplots(figsize=(9,10));boundary.plot(ax=ax,color='#f4f6f5',edgecolor='#33483e',linewidth=.7)
    points.plot(ax=ax,color='#bc3e36',markersize=70,edgecolor='white',linewidth=1)
    for row in points.itertuples():ax.annotate(str(row.selection_order),(row.geometry.x,row.geometry.y),xytext=(6,5),textcoords='offset points',fontsize=9,fontweight='bold')
    ax.legend(handles=[Line2D([0],[0],marker='o',color='white',markerfacecolor='#bc3e36',markersize=8,label='Preliminary sites; labels show greedy selection order')],loc='lower right',fontsize=7)
    decorate(ax,boundary,f'{len(points)} preliminary new-park locations\n{scenario.title()} access; legal availability unverified','© OSM contributors / Geofabrik 2026-11-12, ODbL; WorldPop 2025 CC BY 4.0; ESA WorldCover 2021; USGS Landsat 2025')
    fig.savefig(out/'maps/top10_candidate_locations.png',dpi=150,bbox_inches='tight');plt.close(fig)
    for name,title,column in [('selected_sites','Selected preliminary park polygons','selection_order'),('suitability','Candidate suitability — experimental weights','suitability_score'),('candidate_land','Physically screened candidate land',None)]:
        layer=gpd.read_file(out/'vector'/f'{name}.gpkg')
        vector_map(boundary,layer,out/'maps'/f'{name}.png',title+f'\n{scenario.title()} access; legal availability unverified',column)
    # Explicit matched-destination Euclidean maps, separate from the historical baseline.
    parks=gpd.read_file(out/'vector/existing_green_spaces.gpkg');matched_names=[]
    for evidence in ['strict','provisional']:
        gates=gpd.read_file(out/f'vector/park_entrances_{evidence}.gpkg')
        ids=set(gates.park_id);destinations=parks[parks.park_id.isin(ids)]
        name='euclidean_matched_'+evidence;matched_names.append(name)
        service=destinations.geometry.union_all().buffer(threshold).intersection(boundary.geometry.union_all()) if ids else None
        frame=gpd.GeoDataFrame({'scenario':[evidence],'destination_count':[len(ids)]},geometry=[service],crs=boundary.crs) if ids else gpd.GeoDataFrame(geometry=[],crs=boundary.crs)
        export_vector(frame,out/'vector'/f'{name}.gpkg',boundary);export_vector(frame,out/'vector'/f'{name}.geojson',boundary)
        vector_map(boundary,frame,out/'maps'/f'{name}.png',evidence.title()+' Euclidean coverage — same routed destination parks')
    # Actual-location review forms deliberately retain unresolved evidence fields.
    fields=['candidate_id','latitude','longitude','estimated_entry_latitude','estimated_entry_longitude','area_m2','legal_status']
    review=selected[[c for c in fields if c in selected]].copy()
    for column in ['field_visit_date','reviewer','gate_access_evidence','ownership_record_reference','planning_record_reference','review_decision']:
        review[column]='pending'
    review.to_csv(out/'tables/field_legal_review_checklist.csv',index=False)
    provider_path=cfg['_root']/'data/processed/population_provider_check.json'
    provider=json.loads(provider_path.read_text()) if provider_path.exists() else None
    check={'actual_run_status':report['status'],'mandatory_stages_passed':len(report['stages']),'selected_sites':len(selected),
        'selected_distinct_parent_groups':selected.site_group_id.nunique(),'max_hard_exclusion_overlap_m2':max(overlaps,default=0),
        'benefit_recomputed_from_unique_native_ids':gain,'unique_newly_served_cells':len(covered),'all_candidate_scores_reproduced':True,
        'mapped_protected_areas':len(protected_layer),'authoritative_statutory_coverage':'unverified',
        'coverage_comparison':comparison,'population_provider_comparison':provider,
        'field_validation':'not_performed','legal_status_counts':selected.legal_status.value_counts().to_dict(),
        'machine_run_report_unchanged_by_this_script':True}
    (out/'reports/final_output_validation.json').write_text(json.dumps(check,indent=2))
    supplemental=['mapped_protected_areas','ranked_candidate_locations','top10_candidate_locations']+matched_names
    (out/'reports/supplemental_layers.json').write_text(json.dumps({n:{'file':f'vector/{n}.gpkg','source':'actual processed layers; generated by scripts/finalize_reports.py','sha256':checksum(out/'vector'/f'{n}.gpkg'),'run_started_utc':report['started_utc']} for n in supplemental},indent=2))
    print(json.dumps(check,indent=2))

if __name__=='__main__':main()
