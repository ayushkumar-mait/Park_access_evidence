"""Read-only checks for a completed Park_Analysis run; not field validation.
Run: python check_project.py --project /absolute/path/Park_Analysis
"""
import argparse,json,math
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import pyarrow.parquet as pq


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal'])
    args=parser.parse_args();root=args.project.resolve();import yaml
    config_path=Path(args.config).resolve() if args.config else root/'config/config.yaml'
    cfg_on_disk=yaml.safe_load(config_path.read_text())
    output_path=('output/'+args.study_area) if args.study_area else cfg_on_disk['paths']['output']
    out=root/output_path;checks=[]
    def check(name,condition,detail=''):
        checks.append({'check':name,'passed':bool(condition),'detail':detail})
    try:
        report=json.loads((out/'reports/run_report.json').read_text());cfg=report['effective_config']
        expected={'validation','park_classification','baseline','population','walking_network','heat','accessibility','land_cover','land_feasibility','suitability_optimization'}
        check('All ten full-run stages complete',expected.issubset(report['stages']) and all(report['stages'][s]['status']=='complete' for s in expected),report['status'])
        b=gpd.read_file(out/'vector/study_boundary.gpkg');area=b.geometry.union_all().buffer(.01)
        check('Boundary valid and projected in metres',b.is_valid.all() and b.crs.is_projected and b.crs.axis_info[0].unit_name=='metre',str(b.crs))
        demand=pd.read_parquet(out/'tables/demand.parquet');total=float(demand.population.sum())
        check('Demand IDs unique and counts finite/nonnegative',demand.cell_id.is_unique and np.isfinite(demand.population).all() and (demand.population>=0).all(),f'{len(demand)} cells; population {total:.6f}')
        scenario=cfg['accessibility'].get('scenario','provisional')
        for name in ['strict','provisional']:
            table=pd.read_csv(out/f'tables/population_coverage_{name}.csv')
            check(f'{name}: coverage accounting',(np.allclose(table.served_population+table.underserved_population,table.total_population) and np.allclose(table.served_percent,100*table.served_population/table.total_population)))
            if name==scenario:
                for row in table.itertuples():
                    served=float(demand.loc[demand.walking_distance_m<=row.threshold_m,'population'].sum())
                    check(f'{name}: {row.threshold_m} m matches demand distances',np.isclose(served,row.served_population,rtol=1e-10,atol=1e-5),f'{served:.6f} people')
        matched=pd.read_csv(out/'tables/matched_method_comparison.csv')
        for evidence in ['strict','provisional']:
            gates=gpd.read_file(out/f'vector/park_entrances_{evidence}.gpkg')
            row=matched[matched.scenario==evidence].iloc[0]
            ids=set(str(row.destination_ids).split(';')) if pd.notna(row.destination_ids) else set()
            check(f'{evidence}: identical Euclidean/network park destinations',ids==set(gates.park_id.astype(str)) and int(row.destination_count)==len(ids))
        path=root/cfg['paths']['network'];meta=json.loads(path.read_text())
        node_rows=sum(pq.ParquetFile(path.parent/f).metadata.num_rows for f in meta['nodes_files'])
        edge_rows=sum(pq.ParquetFile(path.parent/f).metadata.num_rows for f in meta['edge_files'])
        check('Network manifest matches actual Parquet row counts',node_rows==meta['nodes'] and edge_rows==meta['directed_edges'],f'{node_rows} nodes; {edge_rows} edges')
        parks=gpd.read_file(out/'vector/existing_green_spaces.gpkg')
        check('Four explicit access classes only',set(parks.access_status).issubset({'public','private','restricted','unknown'}),str(parks.access_status.value_counts().to_dict()))
        check('No unknown park strict eligible',not (parks.access_status.eq('unknown')&parks.strict_eligible).any())
        land=gpd.read_file(out/'vector/candidate_land.gpkg');rank=pd.read_csv(out/'tables/ranked_candidates.csv');sites=pd.read_csv(out/'tables/selected_sites.csv')
        check('Feasible candidate IDs unique',land.candidate_id.is_unique,f'{len(land)} physical candidates; {len(rank)} ranked')
        check('Candidate area/compactness/containment',(land.area_m2>=cfg['land']['min_area_m2']-1e-6).all() and (land.compactness>=cfg['land']['min_compactness']-1e-12).all() and land.is_valid.all() and land.geometry.covered_by(area).all())
        check('Ranked IDs belong to physical candidates',set(rank.candidate_id).issubset(set(land.candidate_id)))
        weights=cfg['model']['weights'];score=sum(rank[k]*v for k,v in weights.items())
        check('Five weights and weighted scores correct',set(weights)=={'population','deficit','feasibility','heat','connectivity'} and np.isclose(sum(weights.values()),1) and np.allclose(score,rank.suitability_score,atol=1e-12))
        check('Suitability ranks correct',np.array_equal(rank.suitability_rank,rank.suitability_score.rank(method='min',ascending=False).astype(int)))
        check('Selected count, IDs and parent groups',len(sites)<=cfg['model']['top_n'] and sites.candidate_id.is_unique and sites.site_group_id.is_unique and set(sites.candidate_id).issubset(set(rank.candidate_id)),f'{len(sites)} selected')
        threshold=cfg['accessibility']['selection_threshold_m'];population=demand[demand.walking_distance_m>threshold].set_index('cell_id').population.to_dict();coverage=json.loads((out/'tables/candidate_coverage.json').read_text());known=set(population);covered=set();gains=[];cumulative=0.
        for row in sites.sort_values('selection_order').itertuples():
            ids=set(coverage[row.candidate_id]);check('Coverage IDs valid: '+row.candidate_id,ids.issubset(known))
            gain=sum(population[i] for i in sorted(ids-covered));covered|=ids;cumulative+=gain;gains.append(gain)
            check('Increment and cumulative benefit: '+row.candidate_id,np.isclose(gain,row.newly_served_population,atol=1e-5) and np.isclose(cumulative,row.cumulative_population_benefit,atol=1e-5))
        additional=sum(gains);before=float(demand.loc[demand.walking_distance_m<=threshold,'population'].sum())
        check('Run benefit agrees with unique cells',np.isclose(additional,report['metrics']['optimization']['additional_population'],atol=1e-5),f'{additional:.6f} people; {len(covered)} unique cells')
        geo=gpd.read_file(out/'vector/selected_sites.gpkg').to_crs(b.crs)
        check('Selected GIS valid and inside boundary',geo.is_valid.all() and geo.geometry.covered_by(area).all())
        points=gpd.GeoDataFrame(geometry=gpd.points_from_xy(sites.longitude,sites.latitude),crs=4326).to_crs(b.crs)
        check('Reported site coordinates inside boundary',points.geometry.covered_by(area).all())
        required=['study_boundary','public_parks','pedestrian_network','euclidean_service','walking_accessibility','population_demand','underserved_population','landcover','land_exclusions','candidate_land','surface_heat','suitability','top10_candidate_locations','before_after']
        check('Main map files exist',all((out/'maps'/f'{name}.png').exists() for name in required))
        print(json.dumps({'project':str(root),'checks':checks,'summary':{'passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks),'population':total,'selected_sites':len(sites),'additional_people':additional,'before_percent':100*before/total,'after_percent':100*(before+additional)/total},'scope':'Output consistency checks only. Not independent shortest-path, native-raster, exclusion-completeness, legal or field verification. Known audit defects can remain even when these checks pass.'},indent=2))
        return 1 if any(not c['passed'] for c in checks) else 0
    except Exception as error:
        print(json.dumps({'project':str(root),'error':str(error),'checks_completed':checks},indent=2));return 1

if __name__=='__main__':raise SystemExit(main())
