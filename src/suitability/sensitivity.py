import pandas as pd
from .scoring import score

def sensitivity(candidates,scenarios):
    records=[]
    for name,weights in scenarios.items():
        scored=candidates[['candidate_id']].copy();scored['score']=score(candidates,weights)
        scored['rank']=scored.score.rank(method='min',ascending=False).astype(int)
        scored['scenario']=name;records.append(scored)
    table=pd.concat(records,ignore_index=True)
    spread=table.groupby('candidate_id')['rank'].agg(['min','max']).reset_index()
    spread['rank_range']=spread['max']-spread['min']
    correlations=table.pivot(index='candidate_id',columns='scenario',values='rank').corr(method='spearman')
    return table,spread,correlations
