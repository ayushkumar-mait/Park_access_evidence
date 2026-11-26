import numpy as np
from .scoring import normalize

def build_criteria(candidates,demand,coverage,network,connections,threshold,missing_heat='block',connectivity_reference_degree=4,connectivity_decay_m=100,min_beneficiary_heat_fraction=.8):
    out=candidates.copy();lookup=demand.set_index('cell_id'); graph=network.graph
    pop=[];deficit=[];heat=[];connectivity=[];heat_fraction=[]
    if connectivity_reference_degree<=0 or connectivity_decay_m<=0:raise ValueError('Connectivity scales must be positive')
    node_lookup={str(n):n for n in graph}
    for row,(node,connection) in zip(out.itertuples(),connections):
        ids=sorted(coverage[row.candidate_id]);people=lookup.loc[ids] if ids else lookup.iloc[0:0]
        pop.append(float(people.population.sum()))
        distances=np.minimum(people.walking_distance_m.to_numpy(float),2*threshold)
        deficit.append(float(np.average(np.clip((distances-threshold)/threshold,0,1),weights=people.population)) if len(people) and people.population.sum()>0 else 0)
        if 'surface_temperature_c' in people and len(people):
            valid=np.isfinite(people.surface_temperature_c)
            fraction=float(people.loc[valid,'population'].sum()/people.population.sum()) if people.population.sum()>0 else 0
            heat_fraction.append(fraction)
            heat.append(float(np.average(people.loc[valid,'surface_temperature_c'],weights=people.loc[valid,'population'])) if valid.any() and fraction>=min_beneficiary_heat_fraction else np.nan)
        else: heat.append(np.nan);heat_fraction.append(0)
        match=node_lookup.get(node) if node else None
        # Unique adjacent nodes; graph degree counts parallel edges twice.
        degree=len(set(graph.successors(match))|set(graph.predecessors(match))) if match is not None and graph.is_directed() else (len(set(graph.neighbors(match))) if match is not None else 0)
        connectivity.append(min(degree/connectivity_reference_degree,1)*max(0,1-connection/connectivity_decay_m))
    out['potential_underserved_population']=pop
    out['heat_valid_beneficiary_fraction']=heat_fraction
    out['mean_deficit_raw']=deficit;out['beneficiary_heat_c']=heat
    out['population']=normalize(pop);out['deficit']=np.array(deficit)
    out['feasibility']=np.sqrt(out.compactness.clip(0,1))
    if np.isnan(heat).any():
        if missing_heat=='retain_missing':
            available=np.isfinite(heat);out['heat']=np.nan
            if available.any():out.loc[available,'heat']=normalize(np.array(heat)[available])
            out['heat_status']=np.where(available,'Observed beneficiary heat','Insufficient observed beneficiary heat; not rankable')
        elif missing_heat=='block':raise ValueError('Missing beneficiary heat values; acquire Landsat or explicitly configure missing_heat: zero')
        elif missing_heat!='zero':raise ValueError('missing_heat must be block or zero')
        # Explicit conservative scenario: no heat benefit, no silent renormalization.
        if missing_heat=='zero':out['heat']=0.0;out['heat_status']='unavailable; zero contribution by configured scenario'
    else: out['heat']=normalize(heat);out['heat_status']='Landsat beneficiary-weighted surface heat'
    out['connectivity']=connectivity
    return out
