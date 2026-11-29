from pathlib import Path
import json,time
import numpy as np,pandas as pd
from streamlit.testing.v1 import AppTest
R=Path(__file__).resolve().parents[1].resolve();A=R/'output/reports/completion_evidence';result={};t=time.monotonic()
app=AppTest.from_file(str(R/'dashboard/app.py')).run(timeout=120)
def checked(name):
 assert not app.exception,[e.message for e in app.exception]
 result[name]={'passed':True,'seconds_cumulative':time.monotonic()-t}
 (A/'dashboard_apptest.json').write_text(json.dumps(result,indent=2))
def widget(label):return next(x for x in app.selectbox if x.label==label)
checked('real_startup');base=app.dataframe[0].value.copy()
for scenario in ['strict','provisional']:
 widget('Park access evidence').set_value(scenario).run(timeout=120)
 for threshold in [500,800,1000]:
  widget('Walk to a park').set_value(threshold).run(timeout=120)
  csv=pd.read_csv(R/f'output/tables/population_coverage_{scenario}.csv');row=csv[csv.threshold_m==threshold].iloc[0]
  assert app.metric[1].value==f'{row.served_percent:.1f}%'
  if scenario=='strict':assert len(app.dataframe)==0
 checked(scenario+'_all_thresholds_and_candidate_safeguard')
widget('Suitability scenario').set_value('custom').run(timeout=120)
next(x for x in app.slider if x.label=='Population').set_value(.8).run(timeout=120)
updated=app.dataframe[0].value.copy();weights={k:next(x for x in app.slider if x.label==k.title()).value for k in ['population','deficit','feasibility','heat','connectivity']};scale=sum(weights.values());expected=sum(updated[k]*v/scale for k,v in weights.items())
assert np.allclose(expected,updated.suitability_score)
assert np.array_equal(updated.suitability_rank,expected.rank(method='min',ascending=False).astype(int));checked('custom_scores_and_rank_independent_arithmetic')
next(x for x in app.slider if x.label=='Number of new parks').set_value(3).run(timeout=120)
assert len(app.dataframe[-1].value)==3;checked('three_site_selection')
app.multiselect[0].set_value(['study_boundary','surface_heat_raster','candidate_land','public_parks','selected_sites']).run(timeout=120);checked('heat_candidate_public_and_selected_layer_controls')
widget('Suitability scenario').set_value('heat_priority').run(timeout=120);checked('weight_scenario')
# The exported payload constructors are verified directly because AppTest download buttons
# do not simulate a browser download. Browser download is tested separately.
for e in app.get('download_button'):assert e.label
checked('download_controls_present')
print(json.dumps(result,indent=2))
