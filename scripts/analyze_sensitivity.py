"""Recompute candidate ranking/selection across access scenarios and walking radii.

Uses saved genuine demand, heat and physical candidates; exact network paths are
recomputed at every radius. Does not change the primary run report or selection.
"""
import argparse,json,sys,time
from pathlib import Path
import geopandas as gpd
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.config import load_config,resolve
from src.accessibility.pedestrian_network import load_network
from src.accessibility.park_access import pedestrian_allowed
from src.accessibility.walking_accessibility import candidate_coverage
from src.suitability.criteria import build_criteria
from src.suitability.scoring import score
from src.suitability.optimization import select_sites


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config');parser.add_argument('--study-area',choices=['district','municipal']);parser.add_argument('--radii',nargs='+',type=int,default=[500,800,1000]);args=parser.parse_args()
    cfg=load_config(args.config,args.study_area);out=resolve(cfg,'output');report=json.loads((out/'reports/run_report.json').read_text())
    if report['status']!='complete':raise ValueError('Complete primary preprocessing first')
    primary=pd.read_csv(out/'tables/selected_sites.csv');radii=sorted(set(args.radii+[cfg['accessibility']['selection_threshold_m']]))
    if any(r<=0 for r in radii):raise ValueError('Radii must be positive')
    net=load_network(resolve(cfg,'network'),cfg['study_area']['metric_crs'])
    obstacles=gpd.read_file(resolve(cfg,'obstacles'),columns=['kind','geometry']).to_crs(net.graph.graph['crs'])
    net.barriers=obstacles[obstacles.kind.isin(['building','water','restricted','barrier'])].copy();del obstacles
    gates=gpd.read_file(resolve(cfg,'entrances')).to_crs(net.graph.graph['crs']);net.passable_gates=gates[gates.apply(pedestrian_allowed,axis=1)].copy()
    physical=gpd.read_file(out/'vector/candidate_land.gpkg');m=cfg['model'];summaries=[];selections=[];primary_match=False
    for scenario in ['strict','provisional']:
        demand=gpd.read_file(out/f'vector/walking_accessibility_{scenario}.gpkg')
        for radius in radii:
            started=time.perf_counter();under=demand[demand.walking_distance_m>radius].copy()
            coverage,connections=candidate_coverage(physical,under,net,radius,cfg['land']['max_candidate_connection_m'])
            take=[i for i,r in enumerate(physical.itertuples()) if coverage[r.candidate_id]]
            working=physical.iloc[take].copy();details=[connections[i] for i in take]
            frame=build_criteria(working,under,coverage,net,details,radius,'retain_missing',m.get('connectivity_reference_degree',4),m.get('connectivity_decay_m',100),m.get('min_beneficiary_heat_fraction',.8))
            missing=int((~np.isfinite(frame.heat)).sum());frame=frame[np.isfinite(frame.heat)].copy()
            frame['suitability_score']=score(frame,m['weights'])
            population=under.set_index('cell_id').population.to_dict();chosen,covered=select_sites(frame,coverage,population,m['top_n'])
            gain=float(chosen.newly_served_population.sum());total=float(demand.population.sum());before=float(demand.loc[demand.walking_distance_m<=radius,'population'].sum())
            ids=chosen.candidate_id.tolist();changed={}
            for weight_name,weights in m['scenarios'].items():
                alternative=frame.copy();alternative['suitability_score']=score(alternative,weights)
                selected,_=select_sites(alternative,coverage,population,m['top_n']);changed[weight_name]=selected.candidate_id.tolist()==ids
            if scenario==cfg['accessibility'].get('scenario','provisional') and radius==cfg['accessibility']['selection_threshold_m']:
                if ids!=primary.candidate_id.tolist() or not np.allclose(chosen.newly_served_population,primary.newly_served_population,atol=1e-6):raise ValueError('Primary sensitivity case does not reproduce actual selection')
                primary_match=True
            summaries.append({'scenario':scenario,'radius_m':radius,'feasible_candidates':len(physical),'benefiting_candidates':len(working),'unranked_missing_heat':missing,'rankable_candidates':len(frame),'selected_count':len(chosen),
                'before_served_population':before,'additional_unique_population':gain,'after_percent':100*(before+gain)/total,'new_native_cells':len(covered),
                'shared_sites_with_primary':len(set(ids)&set(primary.candidate_id)),'weight_scenarios_same_selection':json.dumps(changed,sort_keys=True),'seconds':time.perf_counter()-started})
            chosen['scenario']=scenario;chosen['radius_m']=radius;selections.append(chosen)
            print(scenario,radius,'selected',len(chosen),'additional',gain,flush=True)
    pd.DataFrame(summaries).to_csv(out/'tables/sensitivity_summary.csv',index=False)
    pd.concat(selections,ignore_index=True).to_csv(out/'tables/sensitivity_selected_sites.csv',index=False)
    evidence={'run_started_utc':report['started_utc'],'primary_reproduced':primary_match,'cases':summaries,'scope':'Exact rerouting and full candidate re-ranking/selection across source-evidence scenarios and radii; no field/legal/cooling validation. Weight changes remain score tie-breakers for the primary population-coverage objective.'}
    (out/'reports/sensitivity_validation.json').write_text(json.dumps(evidence,indent=2));return 0

if __name__=='__main__':raise SystemExit(main())
