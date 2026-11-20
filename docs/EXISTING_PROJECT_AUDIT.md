# Existing project audit

Audited the uploaded `Park_Analysis-main.zip` (archive contains 23 entries, 10,348,091 uncompressed bytes; embedded Git revision `41e8cd34804fc4b8eb2c7c69fac3431c42ddb2c8`). Original archive preserved externally by the user; exact scripts, guide and outputs retained under `archive/original/`.

## Architecture and available functions

Three standalone scripts each expose `main()`, with relative working-directory paths and hard-coded constants. `process_local_data.py` geocodes Bengaluru Urban, reads regional Geofabrik land-use and polygon POI shapefiles, filters park/grass/garden/playground/recreation-ground and residential features, clips and exports. `download_data_bangalore.py` expects a nationwide district GeoJSON, filters Karnataka/Bengaluru Urban, then queries OSM. `analysis_bangalore.py` projects to UTM 43N, buffers all green spaces 800 m, builds a 100 m rectangular grid, joins it to the boundary, computes distance to the park union and combines it with binary residential presence.

Supplied inputs:

| File | Original records | Content |
|---|---:|---|
| `data/processed/bangalore_boundary.geojson` | 1 | Nominatim OSM relation 2020589, Bengaluru Urban district |
| `data/raw/bangalore_parks.geojson` | 5,569 | `osm_id`, `code`, `fclass`, `name`; no public-access evidence |
| `data/raw/bangalore_landuse.geojson` | 8,272 | `osm_id`, `code`, `landuse`, `name`; residential polygons |

Original vector outputs include Bengaluru district, green spaces, 800 m services and deserts in `output/bangalore/qgis_layers/`. No original suitability grid is supplied despite documentation referencing it. Additional root output files contain stale Delhi analysis.

## Confirmed defects and assumptions

1. `output/top_sites.geojson`: five projected polygon cells with `state=DELHI`, `district=SOUTH`, coordinates near easting 719,000 and northing 3,161,000. These are not Bengaluru results. `output/park_deserts.png` visibly says “Park Deserts in South Delhi”; the accompanying suitability image is archived with these stale products. No original script in the ZIP regenerates these root-level files.
2. All green-space classes are treated as accessible parks. Upstream shapefile filtering discarded access, entrances and ownership metadata. Even a garden or grass polygon is included. Access cannot be recovered from the cached attributes.
3. 800 m geometric buffers are not pedestrian service areas and can cross barriers. The historical baseline remains clearly labelled.
4. Residential intersection is binary land use, not a population estimate. No real population data or person-weighted statistics existed.
5. Scores reward distance even on buildings, lakes and restricted land. High score is not physical or legal suitability. No candidate parcel generation or multi-site coverage optimization existed.
6. Projected CRS EPSG:32643 is appropriate and retained. Original grid intersects the boundary but cells are not clipped to it; edge cells can extend outside the area. Buffer outputs were not clipped either.
7. Hundreds of thousands of Python box constructions, joins retaining duplicate matches, repeated distances to complex citywide unions and giant GeoJSON grids create bottlenecks. No cache/fingerprints, chunking or stage timings existed.
8. Grid distance normalization can divide by zero. Land-use errors are caught broadly and silently change the model to distance-only.
9. Missing `India_Districts.geojson`, `southern_zone_osm/gis_osm_landuse_a_free_1.shp`, `gis_osm_pois_a_free_1.shp` and sidecar files make the documented preprocessing unreproducible. Output folders are not consistently created.
10. The `features_from_bbox` ordering is inconsistent with the modern OSMnx API. Replacement uses the validated boundary polygon directly.
11. No pinned dependencies, tests, data dates, license catalog, logging, configuration, heat analysis, routing, or interactive dashboard.
12. District and municipal boundaries are not interchangeable; cached boundary is explicitly a district. Its original retrieval date and OSM version are unknown; ZIP timestamps do not establish data vintage.

## Retain / refactor / replace

Retain genuine supplied boundary and source layers without altering them; preserve originals and derived layers in the archive. Reuse the correct UTM projection, clipping concept, residential filtering and 60/40 baseline formula. Replace hard-coded source paths with central config, national/regional shapefile dependency with supported ingestion, per-cell loops with vectorized chunk construction and spatial indexes, and unrestricted result exports with boundary validation.

New architecture: `src.data` → independent population / network / heat / land-cover preprocessing → walking demand analysis and physical candidates → community-benefit criteria → weight scenarios → greedy population coverage → maps/reports/dashboard. Each stage records inputs and status. Missing evidence blocks dependent recommendations instead of being silently filled. See `ARCHITECTURE.md`.
