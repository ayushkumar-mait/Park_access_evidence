# Acquisition and ingestion

Run commands from the project root inside the installed virtual environment. All acquisition uses real providers and raises explicit errors. Offline inventory: `python scripts/prepare_data.py --offline`. Cached rasters and original vectors are already included.

## Population

`python scripts/prepare_data.py --fetch population` requests WorldPop Global2 R2025A, 2025 by default, approximately 100 m people-per-cell data for the district **bounding rectangle**. The local processor applies district-edge fractions once. API response headers/product catalog are checked, and product metadata/requests are logged. Set `population.year` before acquisition to request another year supported by the provider. The country-file metadata endpoint supplies the original dataset URL and product citation. No API key is required within public limits. A national file can exceed 1 GB; avoid downloading it unnecessarily.

Alternatively ingest a locally downloaded WorldPop raster with verified metadata:

```bash
python scripts/prepare_data.py --ingest population --source /absolute/path/population.tif --metadata /absolute/path/population_metadata.json
```

Copy `data/raw/metadata.example.json` and replace every example field. Set `population.year`, `population.source_url`, and `population.units` to the actual product. Supported units are `people_per_cell` and `people_per_km2`. Missing CRS, rotated grids, negative valid values and unknown units are rejected. A remote COG can be clipped with `--raster-url HTTPS_URL --metadata metadata.json`; use only a verified source supporting range reads. Keep population on native cells; do not bilinearly resample cell counts.

## WorldCover

`python scripts/prepare_data.py --fetch worldcover` computes intersecting 3° tile IDs, reads AWS COG windows, and mosaics district clips. Current boundary uses `ESA_WorldCover_10m_2021_v200_N12E075_Map.tif`. Public CC BY 4.0 data, no credentials. Nearest-neighbour classification at `landcover_resolution_m` is explicit; topology and apparent area can change. Keep original 10 m input for comparison. No Dynamic World probability/confidence layer is acquired; WorldCover confidence is reported as classification-only.

## Landsat

`python scripts/prepare_data.py --fetch landsat` searches the public Planetary Computer `landsat-c2-l2` STAC catalog for March–May of `heat.year` (2025 by default), chooses the least scene-cloud-cover L2SP scene in each configured hot month, signs public read URLs, and clips four DN/QA bands. Temporary read signatures are not stored. Source asset URLs, scene IDs, timestamps, cloud percentages and hashes are stored in `landsat_scenes.json` and the acquisition log. Selection currently searches the first 100 catalog matches; check coverage and seasonal representativeness for different study areas. The time window is specifically March–May; custom hot months outside this period require changing the search window in `acquire_landsat`.

Alternative manual download: open [USGS EarthExplorer](https://earthexplorer.usgs.gov/), use the district boundary and March–May date filter, choose Landsat 8–9 Collection 2 Level-2, download an **L2SP** product and its ST_B10, QA_PIXEL, QA_RADSAT and ST_QA files. SR-only L2SR products do not provide valid surface temperature. Account authentication may be needed there. Copy `landsat_scenes.example.json` to `landsat_scenes.json`, replace all example values using MTL metadata and real files, and use paths relative to the manifest. Each scene's four bands must share CRS, transform, width and height. Different scenes are aligned after QA masking. An optional Earth Engine script is provided; it requires your own authenticated project and uploaded boundary asset.

## OSM graph, public parks and entrances

```bash
python scripts/prepare_data.py --fetch network
python scripts/prepare_data.py --fetch parks
python scripts/prepare_data.py --fetch entrances
python scripts/prepare_data.py --fetch obstacles
```

OSMnx retrieves walkable ways, all disconnected components and unsimplified vertices. Explicit `oneway:foot` and access restrictions are filtered; graph bridges/underpasses follow mapped topology. Motor-vehicle one-way rules do not automatically restrict walking. The cache contains exact OSMnx requests. Networks can be ingested as OSMnx GraphML via `--ingest network --source ... --metadata ...`. GraphML must carry CRS and node x/y coordinates, with positive metre edge lengths. Use OSMnx-generated files rather than arbitrary NetworkX files with invented lengths.

Parks are written separately to `data/raw/parks_tagged.gpkg`. Update `paths.parks` only after successful download/review. `access=yes/public/permissive/designated` or an evidence-backed `municipal_public` field establishes the model's public class; `private/no/customers/permit/members` excludes access. All other cases remain unknown. Golf courses remain restricted. Supply mapped Point entrances in `entrances.gpkg`; explicitly restricted entrances are excluded. Mapped and estimated entrances both require field verification. Estimated path-boundary intersections are preferred; nearest mapped path estimates are allowed only within configured snapping distance. Toggle estimates with `allow_estimated_entrances`.

The initial delivery could not download OSM graph/features through Overpass (resolved by the regional-PBF workflow below): primary Overpass returned 406; alternative service requested meaningful User-Agent then timed out; another mirror timed out; one failed DNS. The downloader sets an application User-Agent and permits an explicitly configured alternate server. Respect provider policies; a district-wide request may be costly. No repeated unbounded retries are implemented.

## Physical exclusions and restrictions

Ingest GeoPackages with declared CRS. Obstacles require `kind` with values `building`, `road`, `railway`, `water`, or `restricted`. Buildings/water/restricted features must be polygonal; roads/railways may be lines and receive configurable preliminary corridor buffers. `--fetch obstacles` classifies OSM features. Local authoritative data can improve completeness. Use the same command form as population with `--ingest obstacles` and metadata.

Provide protected/restricted polygons as `restrictions.gpkg`. An intentionally empty file is permissible only if a documented, authoritative search confirms no applicable restrictions; an empty placeholder is not valid evidence. Strict config requires this layer. Before using master-plan or zoning data, independently establish version, geographic scope, applicability and source rights. The code does not infer legal rules from a downloaded map.

## Wards, verified parcels and boundary replacement

Wards need a unique `ward_id`; overlapping assignment to the same demand origin is rejected. Ward statistics use each native-cell representative point once, with `NaN` ward group retained for unmapped cells. Supply a complete compatible ward system rather than mixing municipal and district units silently.

Verified parcel records need polygon geometry plus `planning_status`, `ownership_status`, `legal_status`, `verification_source`, and `verified_date`. Only a single evidence-backed parcel fully covering a candidate can update status. The operator is responsible for authenticating the evidence; the software cannot independently establish ownership. Without those records every candidate says **Legal availability unverified**.

To use a reliable municipal boundary, preserve the district input and create a new boundary file, update `study_area.name`, `boundary`, `boundary_version` and metadata. Rerun acquisition/processing for the new area. Input hashes and effective config distinguish analyses; do not combine their reported totals.

Delivered heat QA threshold: 3 K, an experimental quality setting. The three selected scenes had median ST_QA uncertainties approximately 2.13, 2.73 and 3.79 K. A 2 K setting would retain little coverage; 3 K retains a conservative subset, and the valid-area/population fractions are reported. Re-evaluate this threshold and scene selection for research use.

## Preferred remediation workflow (supersedes citywide Overpass dependency)

Use `python scripts/build_osm_inputs.py --download` or `--pbf /path/to/southern-zone.osm.pbf`. The regional download is bounded, resumable with range/If-Range checks and validated against Geofabrik's MD5. Its PBF header records the observation timestamp. The spatial subset preserves selected ways' references and relevant area relations; nested relations are completed to depth two. Cached subset reuse checks source hash and geographic bounds. Processing the included `data/cache/bengaluru.osm.pbf` avoids the large regional transfer entirely.

All consumers now use `paths.network`, normally `data/cache/network_raw/network.json`, referencing checksummed Parquet node/edge parts. The name `network_raw` is historical: automatic graph validation sanitizes it and records original/current manifests. `build_osm_inputs.py` writes this format directly. The fallback OSMnx acquisition and local ingestion paths use the same storage contract; GraphML remains an accepted local source format. A JSON manifest cannot be ingested without its referenced part files.

`obstacles.gpkg` contains mapped buildings, transportation, water and barriers with OSM IDs, original tags and buffer assumptions. `restrictions.gpkg` contains mapped protected/ecological/institutional/access restrictions. These are not an authoritative complete legal register. Even after all pipeline stages run, candidate availability remains legally unverified until independent parcel/planning records support it.

Manual entrance validation requires the relevant `park_id`, a Point geometry, `verified`, `verified_by`, `verified_date` and `verification_source`. Do not set verification flags merely to enable strict routing. Current strict results distinguish source-mapped explicit access from independent field confirmation. The dashboard warns when switching access evidence without corresponding candidate preprocessing.
