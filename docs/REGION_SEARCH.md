# Meeting region search: algorithm candidates

Status: research shortlist, not a selected implementation. Phase 1 returns multiple candidate regions in ChatGPT; venue search is deferred.

## Objective and output

Given origins and per-person travel modes, query a Distance Provider for costs to each candidate. Use meters for straight-line mode, seconds for comparable travel-time modes. For each candidate evaluate population standard deviation (original fairness objective), mean, and maximum. Retain non-dominated candidates and near-optimal alternatives. Pure dispersion minimization can favor remote locations, so explore an epsilon-constraint policy: minimize dispersion subject to a configurable mean-cost cap relative to the observed minimum, and an optional user-defined maximum. Do not set production weights or thresholds before validation.

The region output contains a stable region ID, representative evaluated coordinate, evaluated cells or stations, optional polygon and resolution, participant cost vector at representative coordinate, mean/SD/max, provider/provenance, coverage and uncertainty. Return multiple geographically distinct areas; do not imply unmeasured positions within a cell have the same cost. No venue queries in phase 1.

## Candidates

| Priority | Search approach | Reuse / rationale | Limit |
| --- | --- | --- | --- |
| P0 | Exhaustive finite candidate scoring | NumPy or standard library; station set or coarse projected grid; exact ranking on evaluated candidates | Requires N*M cost elements; not a continuous global optimum |
| P0 | Hierarchical coarse-to-fine search | [H3](https://h3geo.org/docs/) or regular metric grid; refine multiple promising regions and preserve exploration budget | Can miss narrow or disconnected optima; grid origin/resolution sensitive |
| P0 | Pareto filtering and epsilon-constraint selection | [pymoo](https://pymoo.org/) or simple deterministic dominance on small matrices; preserve trade-offs; connect neighboring qualifying cells | Objective-space diversity is not spatial diversity; retain spatially distinct ties |
| P0 conditional | Single-source shortest path / precomputed OD matrix | [Halfway](https://github.com/georgebastille/halfway-app), [korea-mcp](https://github.com/Leegwangwoon/korea-mcp), [r5py](https://r5py.readthedocs.io/) for development-time data | Requires local graph or permitted bundled data; static estimates and limited coverage |
| P1 | Isochrone overlap / time-field raster | [korea-isochrone-map](https://github.com/helloGoni/korea-isochrone-map), [Valhalla](https://valhalla.github.io/valhalla/) | Shared reachability bounds max cost, not fairness; need time values for scoring |
| P1 | Network-specific optimal meeting point search | [Yan et al. 2011](https://researchportal.hkust.edu.hk/en/publications/efficient-algorithms-for-finding-optimal-meeting-point-on-road-ne/), [2022 hierarchical search](https://doi.org/10.1049/itr2.12323) | Requires graph access and compatible cost assumptions; not directly applicable to variance or mixed-mode black-box APIs |
| P2 | Evolutionary multi-objective optimization | [pymoo NSGA-II / Omni-Optimizer](https://pymoo.org/algorithms/moo/omni.html) | Many evaluations, stochastic, no guaranteed optimum; benchmark only if necessary |

## Proposed baseline pipeline

1. Resolve origins to coordinates (or stations), define bounded search domain with margins. Never assume convex hull contains all network optima.
2. Generate feasible candidate cells or transit hubs. Prefer precomputed/local costs where available. With pairwise APIs, use a small budgeted sample, not a full fine grid; only use authorized services.
3. Acquire normalized travel costs; keep missing/unreachable separate; require all participants for comparable ranking.
4. Score mean/SD/max deterministically. Select Pareto and epsilon-feasible candidates. Refine several spatially distinct regions plus reserved exploration candidates; keep all observations.
5. Form connected components of qualifying adjacent cells, or station clusters with explicit proximity rules. Use H3 polygon union or regular-grid cell union; no convex hull across disconnected regions. Keep representative actual evaluated points and avoid claiming unsampled interiors are verified.
6. Return a compact shortlist (e.g. 3–5 regions, configurable), per-person times, tradeoffs, search coverage, and budget/approximation warnings.

## Benchmark plan

Compare full finite-grid reference on a local matrix to coarse-to-fine, hub-only, and (where possible) isochrone-pruned search. Compare objective regret, near-optimal region recall, geographic diversity, route-element count, latency, token count, and deterministic repeatability. Use fixed fixtures: two origins (equal-cost locus), three or more origins, distant equal-cost trap, river/bridge barrier, disconnected good regions, unreachable candidates, mixed modes. Keep an exploration allowance and report budget-exhausted status. A public API demo is not a bulk benchmark target.

## Open decisions

Grid resolution, search margins, route budget, mean-cap tolerance, region threshold, spatial separation, and exact algorithm choice are not fixed. Start with offline straight-line and bundled transit fixtures; no dependency on a user CLI, external API key, or unverified public service. Reuse licenses and runtime package compatibility need checking.
