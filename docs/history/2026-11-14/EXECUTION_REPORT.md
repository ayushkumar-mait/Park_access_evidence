# Actual full execution report

**Operational status: complete.** All 10 mandatory stages completed using genuine cached inputs. No execution-status field was manually changed. Results are preliminary under the provisional access scenario; legal availability and independent field access remain unverified.

Run started (UTC): `2026-11-14T06:06:01.862372+00:00`. Measured full-run time: **761.442 seconds**. Cumulative peak process RSS: **2052.39 MB**.

## Stage evidence

| Stage | Actual status | Seconds | Cumulative peak RSS (MB) |
|---|---|---:|---:|
| validation | complete | 4.687 | 983.80 |
| park_classification | complete | 1.237 | 983.80 |
| baseline | complete | 69.653 | 983.80 |
| population | complete | 15.574 | 983.80 |
| walking_network | complete | 262.778 | 1364.47 |
| heat | complete | 23.079 | 1364.47 |
| accessibility | complete | 48.827 | 1364.47 |
| land_cover | complete | 34.793 | 1744.47 |
| land_feasibility | complete | 118.795 | 2052.39 |
| suitability_optimization | complete | 179.921 | 2052.39 |

The runtime above is the actual full run. A subsequent exact optimizer validation fix removed repeated construction of the full population key set. The corrected selector independently reproduced every stored selected ID and benefit on the real dataset in **0.755 seconds**. This isolated selector timing is not presented as a new full-pipeline benchmark.

## Data and geographic definition

- Primary area: supplied **Bengaluru Urban district**, 2,194.19 km², EPSG:32643 for measurement. Municipal/ward geometry was not authenticated; district and municipal results are not mixed.
- Regional OSM snapshot: **2026-11-12T21:23:05Z**, official Geofabrik extract, provider MD5 verified. The 559 MB regional transfer is excluded from the archive; the district subset and compact operational graph are included.
- Raw walking graph: 800,654 nodes / 1,779,095 directed edges. After conservative barrier checks: 800,011 nodes / 1,777,279 edges, with all 2,568 weak components retained. A 1,500 m network margin supports threshold routes at the study edge.
- Mapped exclusions: 828,410 building polygons, 242,942 road features, 1,370 rail features, 2,550 water polygons and 2,120 barriers. Mapped restriction polygons: 6,540. Protected-area-tag subset: 20. Statutory completeness and ownership are unverified.
- WorldPop: 2025 Global2 R2025A, approximately 100 m people per native cell; assigned valid-cell total **8,675,731.93**; 32,425 boundary-intersecting cells have NoData. API comparison for the same product/year/geometry returned **8,675,790.26**, differing by about **58.33 people (0.000672%)**. This is internal consistency, not independent census validation.
- Landsat: 2025-03-29, 2025-04-14 and 2025-05-08; C2 L2SP DN/QA bands. Existing composite retained **94.7402%** valid study coverage; all **3,938,432** source/composite pixel masks and temperatures matched exactly. Surface temperature is not air temperature, and delivered 30 m cells do not imply independent 30 m thermal support.

## Access evidence and estimates

The source classes are 41 public/permissive, 673 private, 22 restricted and 4,186 unknown green-space features. Strict park eligibility uses 33 explicit-public records; provisional eligibility uses 281 records, including clearly labelled probable access. Unknown status is never silently changed to public.

Strict routing has **1** qualifying mapped entrance; provisional routing has **516** mapped/estimated connections. Strict source evidence is extremely sparse: its low coverage is an evidence-availability scenario, not proof that the city's other parks are inaccessible. Field verification has not been performed.

| Scenario | Threshold (m) | Estimated served population | Served % |
|---|---:|---:|---:|
| strict | 500 | 2,295.12 | 0.0265 |
| strict | 800 | 7,692.25 | 0.0887 |
| strict | 1000 | 13,215.83 | 0.1523 |
| provisional | 500 | 445,005.55 | 5.1293 |
| provisional | 800 | 915,612.73 | 10.5537 |
| provisional | 1000 | 1,252,786.11 | 14.4401 |

Ten neighbourhood sample routes reproduced connector-inclusive shortest distances from source edges; all ten numerical checks passed, with zero unverified water crossings in those samples. Mapped-wall/water checks removed 1,816 directed edges without supporting gate/bridge/tunnel/ford evidence. These are source-topology and desktop-data checks; no independent field observation is asserted.

## Candidate processing and selection

- 60,293 open-cover regions → 6,554 monotonic area-prefilter regions → **4,571** feasible fragments in **3,551** parent groups after mapped exclusions, area, compactness and road adjacency.
- **Zero candidates were discarded because of a feature-count limit or arbitrary top-K heuristic.**
- 4,467 candidates reach currently underserved residents; **4,030** have enough observed beneficiary heat to rank. **437** remain explicitly unranked because heat evidence is insufficient; 104 physical candidates have no additional reachable underserved demand.
- All five criteria are normalized and score values reproduce the configured 30/25/20/15/10 weights. Candidate demand is surrounding network-reachable population, not the population on an empty parcel.
- Ten selected sites use ten distinct parent groups. Incremental benefits were recomputed from unique native demand IDs: **877** cells, **82,216.620220** estimated people, without duplicate credit.
- Maximum selected-site intersection with mapped hard exclusions: **8.18e-10 m²** (numerical boundary precision, below the 0.01 m² check tolerance). All selected geometry and coordinates lie in the selected study area.

| Order | Site ID | Latitude | Longitude | Approx. area (m²) | Score | New estimated people | Cumulative people |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | site_f1c166bca69414 | 12.882261 | 77.617281 | 7,634.1 | 0.7342 | 10,119.0 | 10,119.0 |
| 2 | site_3335c38fac423a | 12.931473 | 77.563131 | 9,371.0 | 0.6360 | 9,154.8 | 19,273.8 |
| 3 | site_652b9b957d93c5 | 12.711135 | 77.701089 | 12,358.8 | 0.7482 | 8,642.2 | 27,916.1 |
| 4 | site_5d880400a20249 | 13.011313 | 77.523815 | 5,447.5 | 0.6391 | 8,568.8 | 36,484.8 |
| 5 | site_0dfcf34cff2404 | 13.021717 | 77.679541 | 5,005.4 | 0.7183 | 8,408.0 | 44,892.8 |
| 6 | site_c7fee226d22f1f | 13.033295 | 77.553340 | 9,771.9 | 0.7035 | 8,135.6 | 53,028.4 |
| 7 | site_d3f66acaf87679 | 12.885710 | 77.576172 | 5,356.8 | 0.6147 | 7,705.6 | 60,734.0 |
| 8 | site_3cbafd256eae9d | 12.919481 | 77.528047 | 10,161.9 | 0.6163 | 7,458.2 | 68,192.2 |
| 9 | site_280a1c1cff2e04 | 12.886295 | 77.671923 | 7,489.2 | 0.7097 | 7,029.5 | 75,221.7 |
| 10 | site_b0ae57502b253b | 13.043995 | 77.521289 | 5,195.8 | 0.6918 | 6,994.9 | 82,216.6 |

Every row above is **Legal availability unverified**. Entrance coordinates are deterministic estimates from mapped network geometry and remain unverified. A high score is not ownership, planning approval, construction permission or a cooling-effect forecast.

At 800 m, the provisional model estimates **10.5537%** served before the proposed parks and **11.5014%** after, an increase of **0.9477 percentage points**. These are modelled coverage estimates, not observed outcomes of constructed parks. The historical all-green-space Euclidean baseline includes unknown-access destinations and must not be labelled public walking coverage.

## Verification and dashboard

- **84 automated tests passed**, including complete temporary-fixture execution, PBF/graph/geometry/access/land/population/heat/scoring/selection cases, sparse-route exactness and storage preservation. Synthetic fixtures are not shipped as research observations.
- Real full execution: all ten stages complete. Generated vector layers pass valid-geometry and study-boundary checks; selected sites also pass hard-exclusion, distinct-parent and unique-population-benefit checks.
- Real-data dashboard checks: startup; threshold-to-CSV agreement; strict/provisional evidence agreement; custom score and rank recomputation; park-count selection/map-data changes; surface-heat raster overlay and layer toggles — all passed, zero exceptions.
- The real dashboard initially timed out because population validation reconstructed a large key set per candidate. The set is now constructed once and the corrected selector reproduces the complete real-data selection in under one second on this host. Browser sampling is display-only; all candidates and downloadable GIS features are retained.
- Analytical-window benchmarks and actual full-study stage time/memory are stored in `output/reports/scalability.json`. A ward-sized analytical window is explicitly not an administrative ward. Current ward geometry is not authenticated.

## Reproduce

```bash
python scripts/prepare_data.py --offline
python scripts/run_analysis.py --mode full
python scripts/evaluate_available.py
python scripts/finalize_reports.py
python scripts/benchmark_scales.py
python -m pytest -q
streamlit run dashboard/app.py
```

Full `run_report.json` status comes from pipeline execution. Supplementary verification/maps are produced by documented scripts without altering its status. `FILE_MANIFEST.json` lists deliverable hashes. See the data catalog, methodology, remediation audit and limitations before academic or planning use.
