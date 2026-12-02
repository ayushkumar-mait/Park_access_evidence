# Actual full execution report — 2026-12-01

The actual `run_report.json` status is `complete`; all ten mandatory stages completed. Started UTC: `2026-12-01T07:48:14.824215+00:00`. Actual core elapsed: **719.664 seconds**. Sum of stage times: **717.701 seconds**. Cumulative peak process RSS: **1873.45 MB**. These measurements cover the core pipeline, with valid caches reused, and exclude tests, supplemental processing, sensitivity and QGIS rendering. The population stage used its validated cache; a separate cold vectorized calculation matched every native ID/count and took 2.417 seconds on this host.

| Stage | Status | Seconds | Cumulative peak RSS MB |
|---|---|---:|---:|
| validation | complete | 5.078 | 876.28 |
| park_classification | complete | 1.170 | 876.28 |
| baseline | complete | 61.712 | 876.28 |
| population | complete | 15.698 | 876.28 |
| walking_network | complete | 319.520 | 1806.27 |
| heat | complete | 23.373 | 1806.27 |
| accessibility | complete | 55.668 | 1806.27 |
| land_cover | complete | 35.382 | 1806.27 |
| land_feasibility | complete | 120.858 | 1873.45 |
| suitability_optimization | complete | 79.242 | 1873.45 |

The study is Bengaluru Urban district (about 2,194.19 km²), measured in EPSG:32643. WorldPop native-cell allocated population is **8,675,732.021633** in **232,578** positive cells. There are **32,431** boundary-intersecting NoData cells. Raw OSM graph: 800,654 nodes / 1,779,095 directed edges; revised conservative sanitation retains **800,013 nodes / 1,777,285 edges** and all **2,568** weak components.

Park classes are 41 public/permissive, 673 private, 22 restricted and 4,186 unknown. Strict/provisional eligible parks: 33/281. Routed strict/provisional entrances: **1/518**, representing **1/278** destination park IDs. Eligibility and actual routed destinations are separate concepts. Strict means source mapping evidence, not field verification.

Land screening retains **4,571** physical fragments in **3,551** parent groups, without a computational count cap. **4,030** are rankable; **437** benefiting candidates lack sufficient observed heat and stay unranked. The ten selected sites add **82,216.620220** unique modelled residents. Provisional 800 m coverage is **915,672.833336** people before and **997,889.453556** after, or **10.5544% → 11.5021%**. These are scenario estimates, not observed built-park effects.

Actual software, independent routing/raster/criteria, dashboard, sensitivity and QGIS evidence is in `output/reports/` and `COMPLETION_REPORT.md`. Final postprocessing and validation were executed after the core workflow; no pipeline success status was manually edited. Earlier reports in `docs/history/2026-11-14/` are historical and contain superseded values.
