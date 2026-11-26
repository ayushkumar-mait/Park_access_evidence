"""Greedy incremental population coverage, preserving every valid candidate."""
import math
import pandas as pd

def select_sites(candidates,coverage,population,n=10):
    if n<1:raise ValueError('Requested site count must be positive')
    if candidates.candidate_id.duplicated().any():raise ValueError('Duplicate candidate IDs')
    if not candidates.physical_status.eq('passed_mapped_constraints').all():raise ValueError('Excluded candidate')
    if any(not math.isfinite(float(v)) or v<0 for v in population.values()):raise ValueError('Invalid or negative population')
    scores=candidates.set_index('candidate_id').suitability_score.to_dict()
    if any(not math.isfinite(float(v)) for v in scores.values()):raise ValueError('Nonfinite suitability score')
    known=set(population)  # Never rebuild the entire population key set per candidate.
    remaining=set(candidates.candidate_id)
    resident_sets={cid:set(coverage.get(cid,())) for cid in remaining}
    if any(not ids.issubset(known) for ids in resident_sets.values()):raise ValueError('Coverage refers to unknown population cell')
    parent={};siblings={}
    if 'site_group_id' in candidates:
        for row in candidates[['candidate_id','site_group_id']].itertuples(index=False):
            group=row.site_group_id if pd.notna(row.site_group_id) else row.candidate_id
            parent[row.candidate_id]=group;siblings.setdefault(group,set()).add(row.candidate_id)
    covered=set();rows=[];cumulative=0.
    for _ in range(min(n,len(remaining))):
        if not remaining:break
        best=None
        for cid in sorted(remaining):
            ids=resident_sets[cid]-covered
            gain=sum(population[i] for i in sorted(ids))
            option=(gain,scores[cid],cid,ids)
            if best is None or option[:3]>best[:3]:best=option
        gain,_,cid,ids=best
        if gain<=0:break
        cumulative+=gain;covered.update(ids);remaining.remove(cid)
        if cid in parent:remaining-=siblings[parent[cid]]
        rows.append({'candidate_id':cid,'selection_order':len(rows)+1,'newly_served_population':gain,'cumulative_population_benefit':cumulative})
    return pd.DataFrame(rows,columns=['candidate_id','selection_order','newly_served_population','cumulative_population_benefit']),covered
