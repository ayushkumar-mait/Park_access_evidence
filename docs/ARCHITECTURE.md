# Architecture and data flow

```mermaid
flowchart LR
    A[config.yaml + genuine sources] --> B[Validation / CRS / provenance]
    B --> C[Historical Euclidean baseline]
    B --> D[Population native demand cells]
    B --> E[OSM pedestrian graph + public entrances]
    B --> F[WorldCover + physical / restriction layers]
    B --> G[Landsat + pixel quality masks]
    D --> H[Walking accessibility + underserved population]
    E --> H
    F --> I[Physically eligible candidate polygons]
    G --> J[Surface heat composite]
    H --> K[Candidate-to-community network coverage]
    I --> K
    J --> L[Five normalized criteria]
    K --> L
    L --> M[Weight scenarios / rank stability]
    M --> N[Greedy incremental population selection]
    C --> O[GeoPackage / GeoTIFF / CSV / maps / reports]
    N --> O
    O --> P[Streamlit + Folium dashboard]
```

`src/config.py` resolves project-relative paths and validates CRS/weights. `src/data` handles acquisition, metadata, repair/clipping and export validation. Domain packages contain independently testable pure functions or small I/O units. `src/pipeline.py` orders dependencies, catches stage-specific data errors, records timings and writes actual status. The dashboard reads outputs and recomputes cheap scores/selection without downloading or rerunning expensive GIS operations.

```mermaid
flowchart TD
    RAW[data/raw original and acquired observations] --> PROC[projected / clipped in-memory layers]
    CACHE[data/cache OSM requests and graph] --> PROC
    PROC --> GRID[native raster demand IDs]
    PROC --> LAND[eligible land after hard exclusions]
    GRID --> COVER[per-candidate set of resident IDs]
    LAND --> COVER
    COVER --> RANK[scores + marginal coverage]
    RANK --> OUT[output/vector raster tables maps reports]
    ARCH[archive/original] -. historical comparison only .-> DOC[Audit documentation]
```

Memory/performance: chunk 100 m baseline construction, indexed nearest/spatial joins, native raster blocks for population, local obstacle unions, bounded Dijkstra per candidate, reverse multi-source distance traversal without per-origin paths, compact GPKG intermediates, and cached OSM requests. Land-cover polygonization/seasonal temperature use clipped district arrays; for much larger study regions tile the analysis. Indexed candidate chunks and exact bounded routing retain all feasible sites without a candidate-count limit. Cached application files use data hashes and actual acquisition timestamps; Streamlit cache keys include file modification time. Generated outputs are cleared by prior layer manifest each run to prevent stale recommendations. Do not run two pipelines against the same output directory.

The original sources and products are retained exactly under `archive/original`. Cached original vectors remain untouched. New output directories never ingest old Delhi results. `requirements-lock.txt` records the delivered Python environment; broad compatible bounds live in requirements and packaging metadata.

## Remediation additions

`src/data/osm_extract.py` performs checksum-verified resumable regional acquisition, reference-complete spatial extraction and consistent tagged input generation. `src/accessibility/network_storage.py` persists compact checksummed node/edge Parquet parts. `network_validation.py` records conservative wall/water crossing checks and operational connectivity. `park_access.py` separates evidence classes from strict/provisional eligibility. `src/data/revalidation.py` verifies existing population/temperature inputs and guards derived caches by content fingerprints. `src/profiling.py` labels process memory measurements correctly across platforms.

The live dashboard switches strict/provisional existing-park coverage, uses the saved run's effective model/radius, recomputes scores and rank columns, and updates selected map geometry when the park-count control changes. A low-resolution raster preview supports interactive surface-heat display; the full GeoTIFF remains downloadable. Large downloads are selected one at a time. These operations use cached preprocessing and do not trigger source acquisition or GIS recomputation.

Regional-source and obsolete GraphML files are excluded from the deliverable. A smaller district PBF snapshot and all operational inputs support offline reproduction. Large vector outputs use GeoPackage; small GeoJSON is supplementary. Full study, neighbourhood and explicitly non-administrative ward-sized benchmark reports remain separate from any authenticated ward statistics.


## Completion entrypoints

`run_project.py` orchestrates tests, input inventory, full pipeline, finalization, geographic evaluation, benchmarks, full sensitivity and verification, stopping on failure. All downstream analysis scripts accept `--config` and `--study-area`. Optional `--qgis-python` calls `build_qgis_project.py`, which uses actual QGIS providers, relative layer paths, project serialization/reopen, geometry checks and renders. QGIS lives in a separate runtime. `verify_outputs.py` provides a portable consistency checker. Supplemental outputs carry the primary run ID to prevent stale dashboard layers.
