# Runtime input

Pass JSON to scripts/meetpoint.py via stdin or --input PATH. This direct invocation is for development and regression testing only. End users invoke the MCP Server; its supported request subset is documented in the Cloudflare serving contract. Fields:

- origins: 2–30 objects, id (unique string), lat/lon (WGS84), mode (straight/transit/driving/walking), station (static demo only).
- provider: geometry (default), web_evidence or static_transit.
- step_m: local grid spacing (default 1000), margin_m (default 2000); bounded to 4096 grid centers and local domains.
- mean_slack: prototype fairness selection cap above observed minimum mean (default 0.2); refinement_budget: B's new point evaluations (default 256).
- max_cost: C's common threshold in meters or seconds; omitted = 1.2 times sampled minimax.
- web_evidence only: common time_basis string, evidence list of origin_id, destination {id,lat,lon}, mode, time_basis, source URL, status (ok/unreachable/unsupported/error), duration_seconds for ok. Use prepare_only=true to get the candidate list first; then pass observations and set false. Keep web lookup budget small and explicit. Never fabricate missing rows. Coordinates and route identity must match.
- static_transit only: known station names and approximate public coordinates from the bundled six-station demo. No mixed mode or access walking.

Example geometry:
```json
{"provider":"geometry","origins":[{"id":"a","lat":37.4979,"lon":127.0276,"mode":"straight"},{"id":"b","lat":37.3674984,"lon":127.108454,"mode":"straight"}]}
```

Example static demo:
```json
{"provider":"static_transit","origins":[{"id":"a","lat":37.4979,"lon":127.0276,"station":"강남역","mode":"transit"},{"id":"b","lat":37.3674984,"lon":127.108454,"station":"정자역","mode":"transit"}]}
```

Output contains methods A/B/C/D, status, regions and reasons. Each representative contains costs (value/unit/status/source/time_basis), mean, sd and maximum. Bounds describe evaluated center extents, not a validated polygon. Station results are point-only. Empty regions can be valid. A/B and C use different eligibility policies; explain rather than conflate them.

## Phase 2 Target Catalog workflow

Use `workflow: "target_catalog"` (automatically selected by `provider: "subway_etl_graph"`). Legacy requests remain unchanged. Phase 2 supports:
- provider: subway_etl_graph, geometry, web_evidence. target_provider: station or custom (station default for subway_etl_graph).
- origins: same participant IDs/modes; explicit station name and/or station_target_id can omit coordinates, with station catalog. Provided coordinates are preserved and checked for station identity when using that catalog. Nonstation origins need verified coordinates; graph does not support access routing.
- graph_weight: adjusted (default) or raw. Experimental graph costs, not real travel duration.
- targets (custom): target_id, type, name, point {lat,lon}, optional source and attributes. No production parking dataset implied.
- reference_policy: sample (default), explicit, benchmark (experiment; full catalog reference only after B). mean_cap sets explicit cost cap; mean_slack default 0.2. reference_size default 32, refinement_budget default 256 total logical B evaluations, top_k default 5. C max_cost independent common threshold; default 1.2 times observed minimax.
- meeting_radius_m: default 500, straight-line radius. commercial_region_budget: default 8 unique shortlist regions, 0 to skip. commercial_purpose and commercial_categories (default restaurant/cafe).
- prepare_only: returns actual target catalog without running search; for web_evidence then supply matching destination.id/coordinates, time_basis and evidence.
- commercial: optional object with evidence_kind (web or fixture), searches, observations. Search rows require query_id, region_id, category, query, status (ok/no_results/error); optional reason/retrieved_at. Observations require observation_id, query_id, region_id, category, name, source URL, evidence summary, optional address, kind (poi/area), lat/lon plus coordinate_source URL when coordinates are verified. Only search regions in original commercial_search_plan. Unverified coordinates must be omitted. Empty evidence remains unknown. Fixtures are never real recommendations.

Example:
```json
{"workflow":"target_catalog","provider":"subway_etl_graph","origins":[{"id":"a","station":"홍대입구역","mode":"transit"},{"id":"b","station":"강남역","mode":"transit"},{"id":"c","station":"정자역","mode":"transit"}],"graph_weight":"adjusted","reference_policy":"benchmark"}
```

For developer testing of commercial enrichment, import original phase2_orchestrator.attach_commercial and pass the actual result from run/CLI plus evidence. The remote commercial handoff is tracked in #23. It does not rerun travel search. The optional commercial input to the original entry point also works (recomputes travel). Output contains origin_resolution, graph metadata, reference, methods, meeting_regions with selection history and route details, commercial_search_plan, commercial assessments. No combined commercial weighting; no walking polygons or actual journey time claim. CLI returns structured ProviderError code/reason/details for station resolution problems.
