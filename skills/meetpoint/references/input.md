# Runtime input

Pass JSON to scripts/meetpoint.py via stdin or --input PATH. This is an internal invocation in ChatGPT, not a user CLI. Fields:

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
