# Validation

Run `python -m pytest -q`. The delivered test suite covers boundary location/CRS, repair/deduplication, projected area/distance, outside-study rejection, directed shortest paths, disconnected graphs, snap limits and connector costs, access-unknown exclusion, estimated entrances, thresholds, population counts/units/NoData/edge fractions, duplicate/ward overlap detection, hard land exclusions, minimum size, categorical cover, Landsat scale/QA masks, weight validation, normalization, scenario stability, optional AHP and greedy non-overlapping benefits.

A full pipeline integration fixture creates a small deterministic graph, population, land cover, observed-band-shaped test arrays and synthetic geometries **only in pytest's temporary directory**. It checks every pipeline stage and output contracts including dashboard-readable vectors and valid JSON. It does not establish research accuracy or a Bengaluru benefit. Real-input tests separately check the supplied boundary and the absence of invented public access in supplied green spaces.

Dashboard testing includes Streamlit AppTest startup/exception checks against actual outputs and a local server health check, as reported in `DELIVERY_SUMMARY.md`. It does not imply a human has reviewed every map interaction. Maps are visually inspected from actual generated output. Exact successful test count, timestamps and environment are recorded in the delivery report.

## Research validation still required

1. Establish exact district/municipal vintage and intended administrative scope; do not infer present legal boundaries from an old OSM snapshot.
2. Independently review the acquired pedestrian graph and park-access evidence. Inspect OSM foot restrictions, barriers, bridges, underpasses and unmatched origins. Unmapped paths can overstate deficits.
3. Review `sample_routes.gpkg` in QGIS with independent evidence. Confirm actual gates and off-network connectors; mark evidence separately. Ten actual source-topology route samples are included; field confirmation remains pending.
4. Compare population totals/distribution with a compatible census/GHSL product, quantify omitted NoData and test boundary-cell allocation. Check native units and vintage.
5. Review imagery and field samples for land-cover candidates, buildings/water omissions, corridor buffers, protected land and contiguous usable area.
6. Inspect satellite cloud/QA masks and valid sample coverage. Seasonal LST is not a calibrated thermal comfort measure. Verify sampling representativeness and inter-date registration.
7. Authenticate planning/ownership records and assess legal availability with appropriate local authorities. A metadata field alone does not prove rights.
8. Vary weights, park-size thresholds, snap distances, service radius and cover-resolution choices. Candidate rank stability is model sensitivity, not a confidence interval.

The full operational pipeline completes with genuine inputs; independent checks above remain necessary before interpreting preliminary selections as buildable sites.

## Remediation validation

Additional tests verify private/restricted precedence, institutional/golf exclusions, probable access requiring two positive mapped signals, strict entrance evidence, OSM reference-complete extraction and topology, foot restrictions/directions, candidate retention beyond the old limit, source-group selection, dwelling egress assumptions, wall-opening gates, Parquet topology preservation, and exact sparse bounded paths including parallel edges and fallback for invalid geometric bounds. Test-only inputs remain isolated in temporary directories.

Existing temperature processing was independently recomputed in bounded source windows without creating a new observation raster. All 3,938,432 stored pixel masks and converted medians matched the source evidence exactly. WorldPop's same-product district aggregation was queried separately: agreement with local native-cell fractions is internal consistency, not independent census accuracy validation.

The full real-data CLI is executed with `--mode full`; stage status is read from the generated JSON, never changed to claim success. Final vector validity/containment, hard-exclusion intersections, distinct site groups, coordinate locations and unique incremental resident-cell benefits are checked against actual outputs. Source-topology neighbourhood samples compare reported distance with edge lengths plus both connectors and retain field-review uncertainty.


## Executed final checks

See `COMPLETION_REPORT.md` and `output/reports/completion_validation.json`: 106 software tests, 43 consistency checks, independent all-origin shortest paths/native population/thermal reconstruction/criteria and full-candidate exclusions, six full sensitivity cases, eight real-data AppTest checks and actual QGIS provider/reopen/rendering checks passed. Independent checks can be repeated with `python validation/independent_checks.py`, `python validation/criteria_check.py` and `python validation/dashboard_audit.py`. Field/legal/census ground truth remains outstanding; passing source-data calculations does not replace it.
