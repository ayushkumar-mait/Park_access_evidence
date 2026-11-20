# Bengaluru park-access and site-selection GIS

**GIS-Based Multi-Criteria Urban Park Site Selection Using Pedestrian Accessibility, Population Demand, Land Suitability, and Urban Heat Analysis: A Case Study of Bengaluru**

This project combines maps, walking routes, population estimates, open-land screening and satellite surface temperature to identify underserved communities and rank preliminary park locations. GIS (Geographic Information Systems) lets these different geographic observations be compared in a common coordinate system.

The original implementation has been repaired rather than rebuilt. The complete pipeline now has genuine cached walking, park-access and physical-exclusion inputs. See [the execution report](docs/EXECUTION_REPORT.md) for actual stage results, tests, output counts and remaining uncertainties. **Candidate sites are preliminary planning options; legal availability is unverified.** They are not construction approvals.

## Install and run

Python 3.11+ is required. The tested environment uses Python 3.13 on macOS ARM64. Common GIS wheels are available for major laptop platforms.

```bash
cd Park_Analysis
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
# Exact tested versions for a compatible Python/platform:
# python -m pip install -r requirements-lock.txt
python scripts/prepare_data.py --offline
python scripts/run_analysis.py --mode full
python -m pytest -q
streamlit run dashboard/app.py
```

The included inputs support offline full execution. No key or Earth Engine account is needed. The pipeline can take several minutes; stage time and cumulative peak memory are recorded. Do not run two pipelines into the same output directory. `.env.example` describes optional external access; no credentials are shipped.

`--mode full` exits 2 if any mandatory stage fails. `--mode available` records missing layers while continuing independent work, and must not be treated as proof of full completion. `--mode baseline` runs the historical 60% Euclidean distance / 40% residential-presence model only. `--no-maps` avoids static plotting when debugging. The original scripts remain compatibility entrypoints; exact originals and stale Delhi artifacts are isolated under `archive/original`.

All paths in `config/config.yaml` resolve relative to the project root. The primary study area remains the **Bengaluru Urban district** because a current municipal boundary/version could not be authenticated. It is not silently labelled as the GBA municipal area. Optional `--study-area district` writes a separate comparison run. `--study-area municipal` rejects the unvalidated option until you supply authenticated geometry, version, source and a validated flag; dependent rasters/graph must cover the new area.

## Rebuild the missing-input workflow from real OSM data

The original blocker was a failed citywide Overpass query. The preferred acquisition now uses one official Geofabrik regional extract, a reference-complete Bengaluru subset, and PyOsmium:

```bash
# Download once (about 560 MB), safely resume interrupted transfer, verify MD5:
python scripts/build_osm_inputs.py --download

# Or use a regional PBF already downloaded elsewhere:
python scripts/build_osm_inputs.py --pbf /absolute/path/southern-zone.osm.pbf

# Reprocess the included smaller Bengaluru source snapshot without redownloading:
python scripts/build_osm_inputs.py --pbf data/cache/bengaluru.osm.pbf
```

The source snapshot, provider checksum, OSM IDs, tags and assumptions are recorded. Do not bundle the large regional extract when sharing the application. The included district subset and derived inputs are sufficient to reproduce processing. The graph is stored as a manifest plus **Parquet node and edge parts**, replacing a roughly 634 MB XML GraphML file. All pipeline consumers use the same manifest; directed keys, source IDs, geometry and lengths are preserved and checksummed. GraphML ingestion remains supported through the network loader and ingestion CLI.

The build produces:

- `data/raw/parks_tagged.gpkg`: current tagged green spaces, retaining valid unmatched original geometries as unknown during analysis.
- `data/raw/entrances.gpkg`: mapped gates/access points with source IDs, not assumed field verification.
- `data/raw/obstacles.gpkg`: buildings, roads, railways, water and mapped barriers.
- `data/raw/restrictions.gpkg`: mapped ecological, protected, institutional and access-restricted land; not an exhaustive statutory register.
- `data/cache/network_raw/network.json` and its Parquet parts: cached operational walking graph. The directory name is retained for compatibility; automatic crossing checks sanitize the graph and record the source/sanitized hashes.
- `data/processed/osm_completeness.json`: counts, source problems, network buffer and limitations.

Explicit pedestrian restrictions and foot direction are respected. Shared OSM node IDs define intersections; crossing lines are not automatically joined. Bridges and tunnels retain mapped grade separation. A 1,500 m surrounding graph buffer supports 500–1,000 m routes near the district edge. Automatic checks conservatively remove untagged wall/water crossings unless a mapped gate/bridge/tunnel/ford supports passage. Imperfect mapping can cause false disconnections; inspect sample routes.

## Park-access scenarios

Source classes are `public`, `restricted`, `private`, and `unknown`. A park label alone does not prove public access. Explicit private/restricted tags take precedence; golf courses, nature reserves and institutional grounds are not promoted to general public parks.

- **Strict:** explicit public-access source evidence and a mapped explicit-access or attributed manually verified entrance. No estimated entrances. This is a strict *mapping-evidence* scenario, not a claim that field access has been independently verified. Sparse source evidence can produce very low estimated coverage.
- **Provisional (default):** also includes revocable permissive access and unknown-status parks with both a mapped gate and a walkable boundary crossing. Unknown status stays unknown. Estimated path-boundary connections are labelled unverified.

The pipeline computes both existing-park accessibility scenarios at 500 m, 800 m and 1 km. The dashboard switches their coverage and maps. Candidate benefits use `accessibility.scenario` from offline preprocessing; change that configuration and rerun to obtain candidate priorities under another evidence scenario. Do not relabel provisional candidate benefits as strict results.

Mapped/estimated entrance reports include source and verification status. To replace estimates, supply `data/raw/manual_entrances.gpkg` with Point geometry, `park_id`, `verified=true`, `verified_by`, `verified_date`, and `verification_source`. Attribution must support the claimed verification; the software cannot authenticate evidence on its own.

## Population and heat

WorldPop **2025 Global2 R2025A** is a modelled people-per-native-cell raster, not exact census counts. Cells retain unique native row/column IDs; boundary cells are apportioned once by projected overlap area. Residential polygons are an association field, not a replacement for population. Counts are never summed repeatedly over overlapping park buffers. NoData stays missing. The stored product metadata and same-provider API total check are included; agreement is internal consistency, not independent census validation.

Landsat 8/9 C2 L2SP observations from **2025-03-29, 2025-04-14 and 2025-05-08** support the seasonal surface-heat composite. DN conversion, cloud/fill/saturation masks, ST_QA uncertainty and all existing composite pixels have been revalidated. The raster is reused when content fingerprints match. Surface temperature is not air temperature; delivered 30 m cells do not imply independent 30 m thermal observations. Missing temperatures are not invented.

If needed, acquisition commands remain available:

```bash
python scripts/prepare_data.py --fetch population
python scripts/prepare_data.py --fetch worldcover
python scripts/prepare_data.py --fetch landsat
```

Do not redownload unchanged inputs unnecessarily. Verified caches invalidate on changed observations, boundary or relevant parameters. See [data acquisition details](docs/DATA_ACQUISITION.md).

## Candidate land, scoring and selection

WorldCover grass/bare cover is preliminary physical eligibility. Subtract mapped buildings, infrastructure corridors, water, barriers, existing green spaces and restrictions **before** scoring. The default minimum area is 5,000 m²; compactness and maximum walking-road connection distance are configurable. Numeric mapped widths are used where available; fallback corridor buffers are screening assumptions, not statutory setbacks.

There is no 2,000-site stop and no arbitrary top-K cut. Indexed, chunked processing retains every passing candidate. Exact duplicates are removed, actual overlaps merged, and fragments keep their parent-region ID. Greedy selection conservatively allows at most one fragment per parent group. Independent parcel evidence is required before treating fragments as independently available land.

Each candidate's population demand comes from surrounding underserved residents reachable over the pedestrian network, including both off-network connectors. It does not use the population at an empty parcel centroid as “people served.” Multi-source reversed-graph Dijkstra calculates existing-park distances. Candidate routing uses exact bounded directed Dijkstra; a verified metric lower bound limits its search region safely. This Euclidean bound accelerates the search and is **not** substituted for walking distance. Parallel edge lengths are minimized, never summed.

Five normalized criteria use experimental weights: population 30%, access deficit 25%, physical feasibility 20%, observed surface heat 15%, and pedestrian connectivity 10%. Alternative scenarios report rank sensitivity. Candidates with insufficient observed beneficiary heat remain explicitly unranked under the default `missing_heat: exclude_candidate`; strict `block` is also supported. No missing temperatures are filled.

Selection maximizes **additional** underserved population at each step, with suitability breaking ties. Resident IDs already served by a selected site are removed from later gains. Suitability rank and greedy selection order are different fields. Modelled benefits are not observed outcomes of constructed parks. Every candidate retains planning, ownership and legal verification status.

## Outputs and dashboard

Load `output/vector/*.gpkg` in QGIS. Small interchange layers also have EPSG:4326 GeoJSON; large intermediates use metric GeoPackage/GeoParquet. All exported geometries are checked against the selected boundary. Static maps include title, legend/colour scale, scale bar, north arrow, CRS and attribution.

Key outputs:

| Location | Meaning |
|---|---|
| `output/reports/run_report.json` | Actual stages, effective config, input hashes, timing/memory and metrics |
| `output/reports/EVALUATION.md` | Readable execution results |
| `output/reports/park_classification.json` | Public/private/restricted/unknown evidence counts |
| `output/tables/entrance_verification.csv` | Mapped/estimated entrance evidence |
| `output/tables/population_coverage_strict.csv` | Strict mapping-evidence access estimates |
| `output/tables/population_coverage_provisional.csv` | Provisional access estimates |
| `output/tables/ranked_candidates.csv` | Observed-heat-compatible suitability ranking |
| `output/tables/candidates_heat_unresolved.csv` | Feasible benefiting candidates left unranked due to heat gaps |
| `output/tables/selected_sites.csv` | Up to ten preliminary selections and unique incremental/cumulative benefits |
| `output/tables/scenario_rankings.csv` | Recomputed alternative weights |
| `output/tables/sample_route_validation.csv` | Source-topology/length checks; field review remains pending |
| `output/raster/land_surface_temperature.tif` | Masked seasonal surface temperature in °C |

The dashboard toggles layers, changes coverage thresholds/evidence scenarios, shows heat and constraints, inspects sites, recomputes custom scores, reruns cheap greedy selection and downloads a chosen file. It does not rerun the expensive preprocessing on every slider change. Candidate coverage radius is fixed offline by `selection_threshold_m`; change it and rerun for a different benefit model. Large map displays are sampled; full GIS downloads are retained.

Optional verification after a full run:

```bash
python scripts/evaluate_available.py
python scripts/finalize_reports.py
python scripts/benchmark_scales.py
```

The benchmark uses real data in neighbourhood and explicitly labelled ward-sized **analytic windows**, plus actual full-study timings. A ward-sized window is not an authenticated administrative ward.

Read [remediation audit](docs/REMEDIATION_AUDIT.md), [methodology](docs/METHODOLOGY.md), [data catalog](docs/DATA_CATALOG.md), [validation](docs/VALIDATION.md), [architecture](docs/ARCHITECTURE.md), and [limitations](docs/LIMITATIONS.md). OSM completeness, public access, seasonal heat, parcel rights and municipal boundary vintage still require independent planning/field review.
