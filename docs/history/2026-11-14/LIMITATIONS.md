# Limitations

- The full operational pipeline and ten preliminary selections are available. Mapped inputs do not establish complete physical coverage, independently verified public access, ownership or construction approval.
- The supplied boundary is Bengaluru Urban district from OSM, with unknown retrieval date/version; it is not the 2025 GBA municipal system. OpenCity returned 403. Boundary changes and incompatible wards affect totals.
- Updated OSM observations retain access tags, with strict and provisional evidence scenarios. Valid unmatched original polygons remain unknown-access. Exact-geometry deduplication does not conflate overlapping semantic entities.
- WorldPop 2025 is modelled and source-input dependent; edge apportionment assumes uniform within-cell density. Counts are not current census observations. NoData is missing coverage, and population point representation affects thresholds. No independent GHSL validation was acquired.
- WorldCover 2021 is older than population/heat data. Grass and bare cover can be occupied, ecologically sensitive, privately owned or physically unsuitable. Nearest-neighbour 20 m screening can change narrow features. Confidence/parcel rights are not inferred from cover.
- Landsat samples three low-cloud monthly observations, not every hot-season day or peak pedestrian exposure. LST is not air temperature. Thermal native support (~100 m) is coarser than delivered 30 m pixels; masking and sampling leave uncertainty. No cooling effect is predicted.
- Nearest-node origins/entrances and candidate connections are conservative approximations with unverified straight connectors. Existing mapped building/water restrictions reject obvious intersections; absence of a mapped obstacle does not prove safe/legal access. Unsimplified OSM vertices reduce but do not remove snapping error.
- Public/permissive OSM access tags need independent checking, and mapped gates can be locked or time-limited. Explicit walking one-way tags are handled; complex conditional tags and opening hours are not parsed.
- Road/rail buffers, compactness feasibility, local-degree connectivity and five weights are experimental assumptions, not calibrated statutory planning standards. Candidate compactness is a narrow proxy for physical feasibility after hard gates.
- Candidate processing uses indexed chunks and exact bounded routing without a feature-count limit. Large urban datasets may still require tiling or a regional database. Full district seasonal arrays are held in memory; larger scenes/study regions need blockwise compositing.
- MCDA rank and greedy selection order differ. Selection maximizes incremental residents, using suitability only to break ties. No capital/maintenance budget, acquisition costs, park capacity, environmental justice constraints, stochastic uncertainty or globally optimal allocation is modelled.
- The dashboard changes scores without expensive preprocessing. Existing-park threshold summaries are interactive; candidate coverage threshold is fixed by the preprocessing config. Change it and rerun for a new selection model.
- Static research maps use actual processed layers, including network, exclusions, suitability, top-ten and before/after estimates. Display sampling does not change analytical outputs.
- Ownership/planning status remains unverified without authenticated fully covering records. Even a passed mapped-constraints polygon is a preliminary planning option, never construction approval.

## Remediation-specific interpretation

The updated source workflow uses Geofabrik OSM snapshot 2026-11-12, while population and Landsat remain 2025 and WorldCover remains 2021. This temporal mismatch must be considered. The current district is retained because a current municipal geometry/version could not be authenticated. A 1,500 m graph margin reduces route truncation; destination parks outside the selected study boundary remain outside the study inventory.

Strict access means **explicit public-access source evidence with a mapped explicit-access entrance**, not independently witnessed open gates. Provisional access may use revocable permissive tags, mapped gates plus paths as probable evidence, and labelled estimated entrances. Unknown park status is never changed to verified public merely for routing. All field checks remain pending unless a properly attributed manual validation record is supplied.

OSM mapped protected/ecological/institutional/access-restricted land is an exclusion input, not an exhaustive statutory protected-area register. Completeness and source limitations are exported; all candidate legal/ownership statuses remain unverified without authenticated records. Regional subset extraction can miss an area relation enclosing the bounding box with no member node inside it.

Demand connections may assume egress from a building containing the population-cell representative point. Those assumptions are exported explicitly. Connections through other mapped buildings, water or barriers are rejected. Automatic route checks preserve source topology and lengths and conservatively reject untagged mapped-wall/water crossings; no claim of physical field verification is made.

All feasible candidates survive computational screening; insufficient observed beneficiary heat can leave a candidate explicitly unranked. Fragments of the same original open-cover region retain their common site-group ID, and selection conservatively permits one fragment per group until independently verified parcel identities justify splitting it.
