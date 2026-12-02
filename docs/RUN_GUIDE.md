# Run and check the complete project

## 1. Extract and install

Extract `Park_Analysis_Final.zip` into a folder with at least 8 GB free disk space. Open Terminal in the extracted `Park_Analysis_Final` folder. Python 3.13 is the tested version; the main GIS environment and optional QGIS environment are separate.

```bash
cd /path/to/Park_Analysis_Final
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
```

On Windows use `py -3.13 -m venv .venv` and `.venv\Scripts\activate`. The exact locked environment was tested on macOS ARM64; a different platform may need compatible GIS wheels or `requirements.txt`. The project includes genuine cached data and completed outputs. No API key is needed for offline analysis. Installing packages requires internet access.

## 2. View the completed results immediately

```bash
python -m streamlit run dashboard/app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). Keep Terminal open. Press Control-C to stop. If that port is occupied, add `--server.port 8504` and open `http://localhost:8504`.

The dashboard reads the supplied outputs, so you do not need to rerun the analysis just to view it. It shows map layers, population coverage, criteria, ranks and preliminary selections. If remote basemap tiles are unavailable, the analytical data still loads; tiles require internet.

## 3. Recompute the complete analysis

Stop the dashboard before recomputation. Run:

```bash
python scripts/run_project.py
```

This command runs automated tests, the offline input inventory, all ten GIS stages, supplemental maps and reports, geographic evaluation, scale benchmarks, six access/distance sensitivity cases, and output consistency checks. It stops on a failed command. It does not download new observations or invent missing inputs.

A complete core pipeline took about 12 minutes on the tested Mac, with about 1.87 GB cumulative peak process RSS. Tests, postprocessing, sensitivity and optional QGIS rendering take additional time. Allow more time on a slower computer; an 8 GB RAM machine is a practical starting point. Valid caches are reused. Do not run two analyses into the same output directory.

Generated output files are replaced during a run. Back up results you want to preserve, or use a copied configuration with a different `paths.output`. A partially completed run must not be presented as complete.

To run the individual steps for troubleshooting:

```bash
python -m pytest -q
python scripts/prepare_data.py --offline
python scripts/run_analysis.py --mode full
python scripts/finalize_reports.py
python scripts/evaluate_available.py
python scripts/render_route_details.py
python scripts/benchmark_scales.py
python scripts/analyze_sensitivity.py
python scripts/verify_outputs.py
```

Check `output/reports/run_report.json`: `status` must be `complete`, and all ten stages must be complete. Check `output/reports/sensitivity_validation.json`: `primary_reproduced` must be true. `verify_outputs.py` must exit successfully. These are software/data consistency checks; they do not certify legal ownership or physical public access.

## 4. Open and regenerate the QGIS project

Install QGIS if it is not already installed. Open `output/qgis/Bengaluru_Park_Analysis.qgz` in QGIS. Keep the entire extracted project folder together: its 38 layer references use relative paths. The saved project was built and reopened with QGIS 3.44.14. The core analysis and Streamlit dashboard run without QGIS.

In QGIS, expand the layer groups and toggle the study boundary, public parks, strict/provisional entrances, walking accessibility, population, heat, exclusions, candidate land and top-ten locations. Use Identify Features to inspect IDs, access evidence, area, scores and selection order. Use the layer CRS/properties to inspect measurement units. Open the saved print layout for the overview. Ten context PNGs are also in `output/qgis/`.

To regenerate QGIS outputs after an analysis run, use a Python executable with QGIS bindings. A separate conda environment can provide one:

```bash
conda create -n park-qgis --override-channels -c conda-forge qgis=3.44.14 python=3.12
conda run -n park-qgis python scripts/build_qgis_project.py --output output
```

On the current development Mac, the tested runtime is at `/Users/ayushkumar/Documents/Codex/2026-11-13/imp/work/qgis_env/bin/python`. It is outside the ZIP. With an available QGIS Python runtime, the combined command is:

```bash
python scripts/run_project.py --qgis-python /absolute/path/to/qgis/python
```

QGIS verification is actual provider loading, geometry/area checking, saved-project reopening and headless rendering. It is not evidence of an attended GUI inspection, field visit or legal clearance. A QGIS rebuild is optional for the analytical calculations, but required to refresh QGIS outputs after recomputation because stale generated files are cleared.

## 5. Check each feature

| Feature | Action and evidence |
|---|---|
| Input inventory | Run `prepare_data.py --offline`; inspect `output/reports/data_completeness.json` and data source metadata. Optional wards/parcels/manual evidence can remain absent. |
| Geography | Inspect `config/config.yaml`, `study_boundary.gpkg` and `geographic_validation.json`. The study is Bengaluru Urban district, EPSG:32643 for distances/areas. |
| Park classification | Inspect `park_classification.csv`, public/restricted/unknown GIS layers, and each record's access evidence. Explicit foot denial overrides general public access. |
| Entrance evidence | Inspect `entrance_verification.csv` and strict/provisional entrance layers. Estimated and mapped entrances remain distinguishable. Source-backed strict access is not field confirmation. |
| Walking graph | Inspect `network_connectivity.json`, pedestrian-network and sample-route layers. All components are retained; connector costs are included. Inspect the ten `sample_route_*_detail.png` neighborhood maps for readable route context. |
| Population | Inspect `population_validation.json` and native demand IDs. Partial boundary cells are fractionally apportioned; NoData is not zero population. |
| Historical baseline | Inspect baseline-grid and Euclidean-service layers. This historical all-green-space model includes unknown-access destinations. |
| Matched comparison | Inspect `matched_method_comparison.csv` and the two `euclidean_matched_*` layers. Euclidean and network methods use identical routed park IDs within each evidence scenario. |
| Walking thresholds | In the dashboard switch strict/provisional and 500/800/1000 m. Compare coverage to `population_coverage_<scenario>.csv`. |
| Surface temperature | Toggle `surface_heat_raster`; inspect temperature raster, source-scene manifest and `temperature_validation.json`. It is land surface temperature, not air temperature. |
| Land cover | Toggle land cover and potential-open-land layers; check retained WorldCover classes 30/60 and the configured screening resolution. |
| Exclusions | Inspect buildings, transport, water, protected/restricted and combined land-exclusion layers. Check selected-site intersections in `final_output_validation.json`. |
| Candidate generation | Inspect all 4,571 physical fragments, 3,551 parent groups and `run_report.json`. No candidate count cap is applied. |
| Missing heat | Inspect `candidates_heat_unresolved.csv`: insufficient beneficiary heat excludes ranking without inventing observations. |
| Suitability | Switch weight scenarios or custom sliders; inspect criterion columns, score and rank. Weights affect MCDA scores; population gain is the primary selection objective. |
| Site selection | Change the new-park count, inspect incremental and cumulative unique beneficiaries. Parent grouping prevents double selecting a single source region. |
| Before/after | View `before_after.png` and `before_after_coverage.csv`; the map has separate before and after panels and a discrete legend. |
| Full sensitivity | Inspect `sensitivity_summary.csv` and `sensitivity_selected_sites.csv`: all candidates are rerouted, rescored and reselected for both access scenarios at each radius. |
| Dashboard layers | Toggle study boundary, heat, public parks, candidates and selections. Display sampling does not truncate analytical outputs or full GIS downloads. |
| Downloads | Download dashboard tables/layers; compare IDs and row counts with the full GIS/CSV outputs. AppTest covers control/payload construction, not a browser's file-save dialog. |
| QGIS | Open the QGZ; inspect layers and print layout. Check `qgis_validation.json` for 38 valid providers, successful reopen and ten selected-site area checks. |
| Reproducibility | Run tests and `verify_outputs.py`; inspect `FILE_MANIFEST.json` and the ZIP checksum. |

Dashboard access-distance switches update existing-park coverage. Candidate selection only appears for the access scenario/radius used by its preprocessing. The separate sensitivity CSVs contain fully recomputed alternatives. The dashboard does not secretly reroute all candidates when a coverage control changes.

## 6. Change assumptions and implement new evidence

Edit `config/config.yaml` for the walking scenario/radius, minimum area, compactness, connection distance, model weights or site count, then run the complete workflow again. Both existing-park scenarios are always reported. Example: set `accessibility.scenario: strict` to recompute strict candidate priorities. Use `--config /absolute/path/alternative.yaml` consistently for all individual commands; `run_project.py` passes it through for you.

Use `python scripts/run_project.py --study-area district` for the configured separate district comparison. The municipal option deliberately rejects unvalidated geometry. To use a municipal/ward study, first obtain authenticated geometry, source, date/version and coverage; configure it and verify that all rasters and the buffered graph cover it. Do not label an analytical window as a real ward.

To refresh OSM from the included genuine source subset:

```bash
python scripts/build_osm_inputs.py --pbf data/cache/bengaluru.osm.pbf
python scripts/run_project.py
```

For a new regional source, see `DATA_ACQUISITION.md`; the download can be large and results can change. Rebuilding genuine graph inputs before sanitization is required if changing obstacle/access rules after a previous graph was sanitized.

For verified entrances, collect actual observations and create `data/raw/manual_entrances.gpkg` with Point geometry and `park_id`, `verified=true`, `verified_by`, `verified_date`, `verification_source`. Use current stable IDs from the classified park layer. IDs include the source namespace and normalized geometry hash; row order does not change them. Geometry edits require reviewing evidence again. `data/processed/park_id_migration.csv` documents migration from older sequential IDs; it is not proof of verification. Unknown or stale attributed IDs are rejected.

For each selected site, use `field_legal_review_checklist.csv` to record dated gate/route observations, ownership records, statutory planning/protected-area checks, reviewer and decision. Its entries are intentionally pending. Do not mark them verified without evidence. Importing a file does not authenticate the source. Authenticated parcels and wards need documented full coverage and matching CRS/boundary before use.

## 7. Troubleshooting

- `ModuleNotFoundError`: activate `.venv` and install requirements using `python -m pip`, then rerun the failed step.
- Missing optional wards/parcels/manual evidence: review limitations; they are not required to run the supplied provisional district model. Missing mandatory input: restore the included file or acquire it using the documented scripts.
- `run_report.json` is not complete: inspect its failed stage and Terminal error. `--mode available` is diagnostic and does not establish complete analysis.
- Empty/very low strict coverage: inspect entrance evidence; sparse source evidence is not proof all other parks are inaccessible.
- `No module named qgis`: use the separate QGIS Python runtime, not the main pip environment.
- QGIS invalid paths after moving: keep the whole folder intact and open its QGZ; do not move just the QGZ.
- A few GDAL PNG-update/deprecated-font messages appeared in the tested QGIS runtime, while rendering, geometry checks and project reopening succeeded. Treat export return codes and `qgis_validation.json` as evidence; investigate an actual nonzero exit or invalid provider.

Scientific limits are in `LIMITATIONS.md`. The software and supplied-data workflow are complete; field access, ownership, authenticated municipal boundaries and independent ground truth remain external research tasks.
