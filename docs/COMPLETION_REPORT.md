# Completion report — 2026-12-01

The software fixes and supplied-data workflow are complete. All ten mandatory stages were rerun on genuine inputs, **106 automated tests pass**, and **43 output checks pass**. This is computational completion, not independent confirmation of public access or buildability.

## Audit finding closure

| Finding | Implemented correction | Executed evidence |
|---|---|---|
| F01: mismatched Euclidean destinations | Separate matched strict/provisional comparisons use exactly the park IDs represented by routed entrances; historical baseline stays separately labelled | Regression; `matched_method_comparison.csv`; 1/278 exact routed park IDs; two new GIS/map layers; output checks |
| F02: pedestrian denial precedence | Foot denial takes precedence in park classification, entrance use and gate exemptions; explicit positive foot passage can override general restriction without promoting private parks | Promoted failing audit fixtures now pass; graph regenerated from genuine pre-sanitation topology; final strict/provisional entrances 1/518 |
| F03: stale supplemental outputs | Clear generated namespaces on initialization; supplemental manifests carry primary run ID; dashboard rejects mismatched IDs | Regression fixtures cover cleanup; final supplemental layers match actual current run |
| F04: omitted partial population cells | Floor start/ceil end, exact boundary fractions, versioned cache, vectorized native-cell allocation | Independent whole-raster count: 232,578 cells, total 8,675,732.021633; zero unmatched IDs; max cell error below 3e-10 people; cold path also matched |
| F05: contained source regions | Merge positive-area intersections including containment, retain touching unrelated regions separately | Containment and touching regressions; all 4,571 final candidates independently checked against 1,088,854 exclusions |
| F06: unstable manual park IDs | Source-qualified normalized-geometry identity; stale/unknown attributed IDs rejected | Namespace/reorder regressions; 4,922 old-to-new IDs cross-checked against final layer in `park_id_migration.csv` |
| F07: ambiguous cartography | Discrete comparable before/after panels; ten readable neighborhood route detail maps; ten QGIS site contexts | Rendered maps visually inspected; selected locations/areas and QGIS provider/project checks |

## Actual validation

- Software suite: **106 passed**, 48.34 seconds in the final full test execution (123 dependency deprecation warnings). Synthetic test fixtures are not used as research observations.
- Full pipeline: ten complete stages; actual elapsed **719.664 seconds**, with cumulative peak process RSS **1,873.45 MB**. Stage sum is 717.701 seconds; valid caches were reused. Sensitivity and postprocessing are additional work.
- Geographic evaluation: all **36** GeoPackage layers valid and within the selected district.
- Independent graph reference: **800,013** nodes, **1,777,285** directed edges, **2,568** weak components; no missing endpoints, denied foot edges or invalid lengths.
- Independent SciPy shortest paths: every saved strict/provisional origin matches connector-inclusive distance, with **zero** distance or finite-status discrepancies. Nineteen distinct selected/sampled candidate routes have **zero** beneficiary-ID differences.
- Independent criteria: all **4,467** benefiting candidates checked; potential population, heat fraction, heat, deficit, normalized criteria, feasibility and connectivity reproduce with zero measured numerical error. All **4,571** physical fragments pass the mapped-exclusion tolerance (0.01 m²); maximum summed overlap is about 8.5e-6 m².
- Independent thermal reconstruction: all **3,938,432** masks/conversions/medians match; 94.7402% valid study coverage. This validates processing against source observations, not air-temperature accuracy.
- Dashboard AppTest: eight checks passed for real startup, six coverage cases, candidate safeguard, custom score/rank arithmetic, three-site selection, layer/heat controls, weight scenario and download controls. Browser file-save dialogs were not simulated.
- Actual QGIS **3.44.14-Solothurn**: 38 valid providers, ten selected-site geometry/area checks, saved project reopened successfully; all 38 datasource references are relative. One overview and ten site-context renders were generated. This is a headless QGIS review, not attended desktop or field verification.
- Final code/components were validated individually after the full core run. The combined helper was updated to call the same steps, including sensitivity and route-detail maps; the long core pipeline was not needlessly repeated after adding those orchestration steps.

## Full access/distance sensitivity

Every case reroutes all 4,571 physical candidates, rebuilds beneficiary criteria, removes unresolved heat from ranking, and recomputes greedy selection. The primary provisional 800 m selection reproduces exactly.

| Access evidence | Radius m | Rankable | Additional modelled people | After served % | Shared sites with primary ten |
|---|---:|---:|---:|---:|---:|
| strict | 500 | 4031 | 33,228.04 | 0.4095 | 7 |
| strict | 800 | 4038 | 89,481.73 | 1.1201 | 7 |
| strict | 1000 | 4029 | 143,913.26 | 1.8111 | 7 |
| provisional | 500 | 4029 | 32,756.22 | 5.5077 | 7 |
| provisional | 800 | 4030 | 82,216.62 | 11.5021 | 10 |
| provisional | 1000 | 4018 | 121,297.50 | 15.8382 | 8 |

Four alternative weight scenarios were also rescored and reselected in each case. All retained the same selected IDs for their respective case. This is expected for a maximum-marginal-population objective: weights break suitability ties; they do not replace that objective. Different distance/access cases do change priorities. No global optimum, construction-cost model or cooling-effect estimate is claimed.

## Evidence and reproduction

`output/reports/completion_validation.json` records this run's checks. Raw logs, independent calculations and AppTest evidence are in `output/reports/completion_evidence/`. Portable independent check scripts are in `validation/`; run them from the project root with the main environment. They use their own reference calculations rather than treating a completed status as proof. The primary run status was generated by execution and was not manually promoted.

`RUN_GUIDE.md` gives installation, the one-command workflow, QGIS setup and each feature check. `FILE_MANIFEST.json` and the adjacent archive SHA-256 support delivery integrity. Earlier reports are retained under `docs/history/2026-11-14/` and explicitly superseded.

## External evidence still required

All ten sites remain **legal availability unverified**. The included `field_legal_review_checklist.csv` contains actual selected-site coordinates and pending reviewer/evidence fields. Field gate/route checks, authenticated ownership/planning/protected-area records, a current municipal/ward boundary, and independent census/thermal ground truth cannot be supplied by code or inferred from OSM. The study therefore remains preliminary planning research under explicit data limitations.
