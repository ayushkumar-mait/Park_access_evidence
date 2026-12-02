# Methodology

## Study area and reproducibility

The working area is the supplied Bengaluru Urban district OSM relation 2020589, not a silently substituted municipal boundary. Read CRS from each source; store geographic interchange as EPSG:4326 and calculate metres/areas in EPSG:32643. Make invalid geometries valid, retain polygon components, deduplicate normalized exact geometry, clip to boundary, and reject non-Bengaluru coordinates. Do not equate exact-geometry deduplication with semantic OSM entity conflation; nested or partly overlapping mapped entities may remain.

All research inputs are genuine. Unit-test fixtures are isolated in pytest temporary directories. Each run records effective parameters, file hashes, stage timing, output counts and errors. Baseline historical files are quarantined and cannot enter dashboard results.

## Historical baseline

Construct 100 m cells in bounded 64-row chunks; spatially clip cells to district. Use spatial nearest joins from centroids to green-space polygons. Let d_i be Euclidean distance to any cached green space, r_i binary intersection with residential land. B_i = 0.6 d_i / max(d) + 0.4 r_i; use zero distance contribution if max(d)=0. This preserves the original weighting but labels residential presence accurately. Baseline service area is the union of all 800 m polygon buffers, clipped to the study area. Buffer circles use 16 segments per quadrant. Overlapping buffers are unioned once, never summed as unique population.

The original method includes unknown-access green spaces. Upgraded comparisons report both the historical all-green-space baseline and a same-public-park Euclidean comparator so destination-set differences are visible. A high baseline grid score is never treated as candidate land.

## Native-grid population

Retain source raster cells rather than resampling population counts. A cell has unique id (row, column), source count p_i and district overlap fraction f_i measured in projected area. Its assigned count is P_i = p_i f_i, assuming uniform population within an edge cell. For density products in people/km², P_i = density_i × clipped_cell_area_m² / 10^6. This is conservative accounting within the selected boundary and avoids duplicated populations after vector intersections. Population conservation here means retained counts equal the sum of valid source counts with these explicit boundary fractions; it is not an assertion of census accuracy.

NoData is reported as missing, never transformed into fabricated inhabitants. Negative valid cells fail validation. Demand includes all occupied native cells; residential association is an ancillary field. A representative point within each clipped cell represents the origin. A point abstraction can misclassify residents living near threshold boundaries; smaller native cells reduce but do not eliminate this uncertainty.

## Pedestrian network and entrances

A directed weighted multigraph G=(V,E) retains disconnected components. Each edge weight is walking length in metres. Use OSMnx walk filters, preserve mapped grade-separated topology, and enforce explicit pedestrian restrictions. Unsimplified OSM nodes reduce nearest-node error. OSM completeness and barriers still require field review.

Strict destinations require explicit public-access evidence. Provisional eligibility additionally allows permissive access or probable access supported by both mapped gates and boundary-crossing walkable paths; unknown source status is retained. Prefer mapped entrances near park boundaries; otherwise estimate mapped-path crossings and finally a bounded nearest path connection. Every mapped/estimated entrance remains labelled unverified; “mapped” does not prove a gate is open. Off-network connectors up to max_snap_m are included in distance. Where obstacle polygons exist, connector intersections with buildings/water/restricted polygons are rejected. This is a conservative straight-connector model and cannot prove legal or practical passage.

For origin i with snapped node v_i, connector c_i, entrance e at node v_e and connector c_e, compute D_i = c_i + min_e [dist_G(v_i,v_e)+c_e]. Multi-source Dijkstra on the **reversed** directed graph preserves origin-to-park reachability and includes source connector costs. Empty sources and disconnected components yield infinite distance and explicit status; failed snaps yield off_network. Do not assign zero or cap the stored distance for inaccessible origins.

For threshold t∈{500,800,1000}, served population S_t = Σ_i P_i I(D_i≤t), underserved U_t = Σ_i P_i − S_t. Each native demand cell contributes once. Ward assignment uses each representative point once and rejects overlapping ward matches. Network outputs are demand-point distances, not fabricated polygon isochrones. Route samples follow stored edge geometries and await manual barrier review.

## Land screening

WorldCover class 30 (grassland) and 60 (bare/sparse vegetation) form an experimental eligibility mask. Reproject classifications with nearest-neighbour, polygonize four-neighbour contiguous regions, intersect district and subtract local spatial-index queried mapped obstacles. Buildings, water, existing green spaces, restrictions and corridor buffers are hard exclusions. Remove remnants below minimum area and compactness. Retain all passing candidates with indexed, chunked processing; no feature-count guard or top-K truncation is applied.

Compactness C = 4πA/L², in [0,1]. Retained candidates must satisfy minimum area (default 5,000 m²) and minimum C. Default 8 m road / 15 m railway buffers are experimental screening assumptions, not statutory setbacks. Change with evidence. Tree cover, wetlands, built-up and cropland are excluded by default class screening; this does not replace protected-land data.

Land verification is separate: passed_mapped_constraints, planning unverified, ownership unverified, legal availability unverified. One fully covering verified parcel record with evidence fields may update these values; the operator must authenticate its applicability. Open cover cannot establish vacancy or public ownership.

## Surface heat

Use Landsat 8/9 Collection 2 L2SP ST_B10. Celsius = DN × 0.00341802 + 149 − 273.15. Reject fill DN=0; QA_PIXEL bits 0–5 (fill, dilated cloud, cirrus, cloud, cloud shadow, snow); any QA_RADSAT flag; ST_QA × 0.01 above 3 K. Scene cloud cover is an initial search filter, not a substitute for pixel QA. The current acquisition selects the least-cloud scene per March–May month; dates and quality are explicit. Monthly image selection can bias seasonal representativeness.

Clip quality-aligned scene arrays, mask first, align valid temperature grids, then calculate per-pixel median. Enforce a minimum fraction of valid pixels within study boundary. Native thermal support is approximately 100 m although products are delivered on 30 m cells; no claim of 30 m independent temperature information is made. Associate demand points with composite temperature; report missing samples. Surface temperature is not air temperature, personal exposure, or evidence that a proposed park will achieve a particular cooling benefit.

## Candidate-community benefits and MCDA

Estimate a candidate's network connection near an actual graph vertex within or near its polygon. All candidate connections require verification. For each currently underserved origin, compute origin→candidate network distance with both connectors and the configured 800 m selection threshold. Keep a set C_j of reachable underserved cell IDs for candidate j.

Raw demand benefit Q_j = Σ_{i∈C_j} P_i. It is the population of surrounding communities reachable over the graph, not the population at the parcel centroid. Deficit H_j is the P_i-weighted mean of min(max((D_i−t)/t,0),1); infinite existing-park distances receive deficit 1. Heat raw T_j is the population-weighted mean valid beneficiary surface temperature. A minimum 80% of beneficiary population must have valid heat samples (configurable); the valid fraction is exported. Insufficient observed heat leaves a candidate unranked by default; the optional block policy stops scoring. No heat values are invented.

Normalize demand and beneficiary heat by (x−min)/(max−min) across feasible benefiting candidates. A constant criterion has zero relative contribution. Physical feasibility = sqrt(C), emphasizing compactness after area/exclusion gates. Connectivity = min(unique_local_neighbours/4,1) × max(0,1−connector/100), an experimental local connectivity indicator. The reference degree (4) and connector decay distance (100 m) are configurable and should be calibrated or varied before inference. Deficit, feasibility and connectivity already lie in [0,1]. Disconnected/no-benefit candidates do not enter ranks.

Weighted linear score V_j = 0.30 q_j + 0.25 h_j + 0.20 f_j + 0.15 τ_j + 0.10 k_j. All configured weights must be nonnegative and sum to 1. These weights are starting assumptions. AHP helper validates positive reciprocal pairwise matrices and reports consistency ratio CR = ((λ_max−n)/(n−1))/RI_n; researchers must assess CR rather than treating computed weights as validated preferences.

Evaluate population-priority, accessibility-priority, heat-priority and balanced weights on fixed criteria. Export ranks, rank ranges and Spearman rank correlations. Ties are explicit; constant scenarios may produce undefined correlations. Sensitivity measures model dependence, not statistical confidence.

## Multiple new parks

Greedy maximum coverage selects candidate j maximizing marginal G_j = Σ_{i∈C_j minus already_covered} P_i; suitability breaks ties deterministically. After each choice update covered IDs. Stop at top_n (10) or when no candidate adds people. Keep suitability rank separate from selection order. Cumulative gains are sums over unique resident-cell IDs. This objective directly prioritizes additional underserved population; it does not optimize the weighted MCDA sum, construction cost, ownership acquisition, or cooling effects. Export newly served and cumulative gains and before/after demand categories.

## Evaluation

Measure baseline union area, public-park network and Euclidean coverage over identical demand cells, served percentages, newly served population, eligibility/verification summaries, rank sensitivity, stage time and boundary validity. Only calculate a number if its required layers exist. Missing graph/exclusions prevent genuine citywide optimization; synthetic integration results are software tests only. No empirical improvement over the original model is asserted without these inputs and route/field validation.

Delivered heat QA threshold: 3 K, an experimental quality setting. The three selected scenes had median ST_QA uncertainties approximately 2.13, 2.73 and 3.79 K. A 2 K setting would retain little coverage; 3 K retains a conservative subset, and the valid-area/population fractions are reported. Re-evaluate this threshold and scene selection for research use.

## Remediated operational model

Regional OSM processing now supplies a 1,500 m buffered, reference-preserving walking graph and contemporaneous park/gate/exclusion observations. The operational graph uses a checksummed Parquet manifest with node and directed-edge parts. Its topology, keys, coordinates and positive metre lengths are retained exactly; the archived large GraphML representation is unnecessary. Physical network map exports contain one geometry per bidirectional segment while the routing graph retains both directions.

Access classes stay public/restricted/private/unknown. Explicit yes/public/designated park access is strict source evidence; permissive access is provisional. A park polygon alone does not establish public rights. Unknown-status parks need both a mapped gate and walkable boundary crossing to become probable provisional destinations, and remain unknown in the source table. Strict entrances must be mapped with explicit access evidence or attributed manual validation; all estimated entrances are provisional only. Source verification is not field verification.

Population-to-graph connectors can include an explicitly recorded assumed exit from the building containing the origin; connections through other buildings, water and barriers are rejected. A mapped passable gate may support a wall-opening connector. Every connector remains subject to unmapped paths/obstacles and opening-hours uncertainty. Road-way access tags are evaluated directly; area-level exclusions do not independently authenticate the rights of every crossing road, so campus and conditional routes require review.

Candidate generation no longer caps the number of features. It repairs and deduplicates geometry, merges actual overlaps, uses monotonic area filtering before expensive subtraction, applies mapped hard exclusions, checks compactness and exact distance to mapped walking roads, and processes chunks. Every passing candidate is retained. Fragments share a source-region ID; selected sites conservatively use distinct parent groups. No heuristic top-K truncation is applied.

For repeated candidate reachability, a reversed sparse directed graph can accelerate bounded Dijkstra. The spatial search bound is used only after verifying that each edge length is at least its endpoint Euclidean chord. Under this condition, any network path of length at most t remains inside the t-metre node ball, so an induced subgraph yields the exact bounded network distances. Parallel edge lengths are reduced by minimum, not summed. If this geometric lower-bound condition fails, the code uses bounded NetworkX routing on the complete cached graph. The final coverage test always includes actual network length and both connectors; a circular buffer is never substituted for walking distance.

Feasible sites without enough observed beneficiary heat retain their missing values and appear in an unresolved table. Default `exclude_candidate` leaves them unranked; `block` can stop strict scoring instead. The heat-weight contribution is never populated with invented temperatures. Ranking uncertainty and all-scientific weighting assumptions remain explicit.


## Completion corrections (2026-12-01)

Explicit pedestrian denial takes precedence at parks and mapped gates; a positive foot tag can override a general passage restriction at a gate/way, while private park status remains conservative. Source-qualified stable park IDs include normalized geometry hashes. Native population windows retain partial final rows and columns. Positive-area overlap merges contained source regions; touching regions stay separate. A new run clears generated output namespaces and supplemental manifests must match its run ID.

The matched Euclidean comparator uses exactly the park IDs represented by the routed entrances in each scenario, recorded in `matched_method_comparison.csv`; the historical all-green-space baseline remains separate. Before/after cartography uses two panels and discrete coverage categories. `analyze_sensitivity.py` reroutes all physical candidates and rebuilds normalized criteria, ranking and greedy selection for both access scenarios at 500/800/1000 m, including alternative weight selections. Weight changes affect score tie-breaks rather than replacing the primary maximum-marginal-population objective.
