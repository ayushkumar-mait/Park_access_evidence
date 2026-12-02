# Remediation audit

The actual `Park_Analysis_Implemented.zip` was inspected before editing: **134 files, 404,715,433 uncompressed bytes**. Every working-copy file matched its archived SHA-256 manifest. The original delivery ZIP is preserved unchanged outside this working project. This remediation extends the existing implementation; the original GIS modules, baseline, raster inputs and tests were retained.

## Verified starting state

The archived execution report was explicitly **partial**. Validation, baseline, population, heat and land-cover stages completed; network, walking accessibility, physical feasibility and optimization were blocked. Passing software fixtures did not establish real-data completion. The archive reported 57 tests, and the initial post-extension regression run independently passed all 57 before additional tests were introduced.

The cached district has 2,194.19 km²; the working green-space layer had 3,544 features, all access unknown. `walk.graphml`, `obstacles.gpkg` and `restrictions.gpkg` were absent. `generate()` raised when candidate count exceeded 2,000. Approximately 60,293 open-cover polygons were present, before physical exclusions. The existing surface-temperature product had 94.7402% valid study coverage. The archive retained obsolete Delhi products only in `archive/original`, which the pipeline did not ingest.

## Confirmed implementation issues and corrections

| Verified issue | Remediation |
|---|---|
| Only live Overpass acquisition for roads/features; endpoints failed | Added PyOsmium regional PBF subset and consistent extraction of graph, parks, gates, buildings, water, barriers and restrictions. Source node IDs define intersections, with a 1,500 m routing margin. |
| All old park access unknown; no strict/provisional distinction | Retain unknown status; classify source-tag evidence, private/restricted cases, and separately labelled probable eligibility. Strict uses explicit public access and mapped explicit-access entrance evidence, never estimated gates. Field verification remains distinct and unperformed. |
| No physical exclusion inputs | Build mapped physical/exclusion layers from the same regional OSM snapshot, preserving source IDs/tags. Protected/institutional mapping is not statutory or ownership authentication. |
| Candidate count was a hard stop | Replace cap with chunked geometry screening and exact road adjacency; retain all passing candidates. Actual overlaps are merged, exact duplicates removed, and source-region fragments share a site-group ID. No arbitrary top-K truncation. |
| A heat gap at one candidate blocked all ranking | Preserve missing heat and report affected candidates as unranked; rank only candidates with sufficient observed beneficiary heat. No temperatures are imputed. |
| Every origin-building intersection prevented a resident leaving home | Allow an explicitly labelled assumed exit from the building containing the origin, while rejecting crossings through other buildings, water and barriers. |
| Connector checks queried spatial index individually per origin | Batch vectorized connector/barrier intersection queries. |
| Repeated graph edge construction and repeated same-node candidate routing | Cache edge GeoDataFrame and bounded Dijkstra results by node. |
| Potential single-source route samples traversed the entire graph | Sample neighbourhood routes within 1 km and route with a bounded search; compare connector-inclusive source paths with reported distances. |
| Repeated observation processing and enormous intermediate GeoJSON | Content-keyed population/temperature reuse, independent raster validation, GeoPackage/Parquet for large layers and small-feature GeoJSON exports only. |
| Dashboard only represented one access scenario | Add strict/provisional coverage controls, meaningful scenario-specific map data, cached weights, and file-choice downloads rather than loading every large output into memory. |
| District/municipal boundary ambiguity | Add explicit study options; keep district primary until a current municipal source and publication version can be authenticated. Routes include a surrounding buffer. |

## Source checks

Official Geofabrik Southern Zone extract was downloaded (559,665,195 bytes); provider MD5 verified **9ffffce26af21cb859646cdf633245ad**. PBF header snapshot: **2026-11-12T21:23:05Z**. Source SHA-256 and HTTP metadata are stored with acquisition evidence. The 559 MB regional source is excluded from the final ZIP; a compact reference-complete Bengaluru subset is cached.

OpenCity main endpoints returned 403; the alternate `www` domain could not be resolved. The government GIS viewer could not be fetched with verified TLS in this runtime. Search metadata also described a **draft** ward resource, which cannot establish the current legal boundary. Certificate verification was not disabled. No unvalidated municipal map was silently adopted. The existing district boundary and its unknown original retrieval date remain explicit.

WorldPop 2025 Global2 R2025A was revalidated rather than redownloaded: product metadata, single-band CRS, extent, nonnegative counts, NoData and native-cell semantics checked. Existing assigned counts preserve one contribution per native row/column ID.

The heat composite was compared against every pixel of its three aligned source scenes in bounded windows: **3,938,432 pixels checked, maximum conversion/median difference 0.0 °C**, with identical finite/NoData mask. Acquisition dates are 2025-03-29, 2025-04-14 and 2025-05-08. This validates processing consistency, not independent temperature accuracy or full-climate representativeness.

## Validation and status

New tests cover source-tag access classes, probable/strict evidence, estimated-entrance exclusion, PBF reference-complete extraction, OSM graph topology and polygon readers, walking filters/directions, barrier checks, origin-building exit assumptions, unlimited chunked candidate retention, and same-parent selection constraints. Actual final test counts, real-data stage results, route checks, time/memory and output counts are recorded by the executed pipeline and `docs/EXECUTION_REPORT.md`; this audit does not substitute software capability for successful real-data execution.


## Subsequent independent-audit corrections

The December 1 completion fixes F01–F07, reruns the actual full analysis and adds exact reference checks, full scenario/distance sensitivity and QGIS review. See `COMPLETION_REPORT.md` for the current evidence and remaining external research tasks. Earlier timings in this historical remediation narrative are superseded by `EXECUTION_REPORT.md`.
