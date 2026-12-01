# meetpoint-skill

An AI agent skill for finding fair and efficient meeting areas and venues using multiple origins, transportation modes, and real travel times.

**Status:** Design / research. Not yet an installable or validated skill.

## Goal

Given N participant origins, find one or more practical meeting areas that balance travel fairness and efficiency, then optionally recommend venues satisfying the user's preferences. Distribute the solution for **ChatGPT**, not a user-side CLI. Phase 1 returns multiple candidate meeting regions; venue recommendations are a later extension. End users must not need to obtain API keys, install a CLI, or configure local credentials. Avoid a custom hosted routing service initially. Public plugin packaging and ChatGPT runtime support require validation.

## Problem definition

For candidate destination x and participant i, let d_i(x) be the cost returned by a Distance Provider. The original objective is minimizing the population standard deviation of these costs. Also evaluate mean cost and maximum individual cost independently, since minimizing deviation alone can select a distant but equally inconvenient location.

- Base problem: straight-line geographic distance.
- Extensions: public transit, driving, walking, participant-specific mixed modes, and venue search within recommended areas.
- Use distance in meters for the geometric problem; use door-to-door duration in seconds as the common cost when comparing travel modes. Do not mix distance and time in one objective.
- Preserve multiple near-optimal areas and report trade-offs (fairest, fastest, minimax, balanced). Exact weighting, search bounds and area thresholds remain open.
- Re-evaluate actual venue coordinates; no global optimum claim without an exhaustive or otherwise justified search.

## Design principles

- **Skill-first:** The agent interprets natural language and selects available mapping tools; prefer existing Skills, Plugins, MCP tools and supported APIs over building a routing engine.
- **Deterministic-first:** Use executable scripts for geometry, matrix validation, scoring, ranking, region extraction and other repeatable computation. Avoid spending LLM tokens on numerical calculations or sending full route payloads to the model.
- **Reuse existing algorithms:** Evaluate established optimal meeting point, equitable facility location, Pareto and aggregate nearest-neighbor methods and compatible open-source implementations before writing new algorithms.
- **Provider-independent:** Keep travel-time acquisition separate from optimization and venue search. Allow providers to vary by mode and region.
- **Evidence and uncertainty:** Record provider, mode, query time, requested travel time, units and missing/unreachable status. Never invent travel times or silently substitute straight-line estimates for real routes.
- **Cost and privacy:** Prefer authorized batch queries and permitted caching. Do not publish private origins, API keys or restricted provider data.

## Initial roadmap

1. Validate keyless Distance Providers in ChatGPT (not merely a developer CLI); reject required user-supplied API keys.
2. Define normalized inputs, outputs and provider capability contract.
3. Evaluate and reuse all four candidate search methods (A–D), with shared deterministic scoring and explicit method availability; implement scoring with fixtures.
4. Validate candidate search with real routes and quantify API calls, latency and token usage.
5. Package and validate region recommendations in ChatGPT. Add venue lookup and final route re-scoring in a later phase.

## References to evaluate

- [Halfway](https://github.com/georgebastille/halfway-app) — transit graph and fairness/efficiency trade-offs.
- [rendezvous-mcp](https://github.com/forgesworn/rendezvous-mcp) — meeting venue and routing tool interface.
- [r5py](https://r5py.readthedocs.io/) — travel-time matrix generation.
- [Mapbox Agent Skills](https://github.com/mapbox/mapbox-agent-skills) — geospatial agent tool use.

Provider selection, deployment compatibility and third-party licenses must be validated before adoption. See [Distance Provider research](docs/DISTANCE_PROVIDERS.md) and [Region search algorithm candidates](docs/REGION_SEARCH.md).
