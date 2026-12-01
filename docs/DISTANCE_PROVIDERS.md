# Distance Provider research

Research snapshot: 2026-12-01. All external providers below are candidates, not tested dependencies. No credentials, live route calls, or installation tests were performed.

## Existing skills and tools

| Candidate | Modes | Interface | Constraints |
| --- | --- | --- | --- |
| [korean-transit-route](https://github.com/NomaDamas/k-skill/blob/main/docs/features/korean-transit-route.md) | Korean public transit including access/egress walking | ODsay searchPubTransPathT, Kakao geocoding | ODSAY_API_KEY and registered egress IP; one origin/destination per call; arrival/departure-time support not established |
| [kakao-map](https://github.com/NomaDamas/k-skill/blob/main/docs/features/kakao-map.md) | Korean driving, POI/geocoding | Hosted k-skill proxy or self-hosted proxy | Hosted service quota, privacy and permission constraints; documented driving endpoint is pairwise; not a walking provider |
| [Mapbox Agent Skills](https://docs.mapbox.com/location-ai/agent-skills/) / [MCP](https://github.com/mapbox/mcp-server) | Driving, walking, cycling | matrix_tool, directions_tool | Token/authentication; no public transit in Matrix API; Korean route quality needs validation |
| [Google Maps Experience agent tools](https://developers.google.com/maps/ai/maps-experience-agent-tools/compute-routes) | Driving, walking, cycling, transit (where supported) | MCP/REST compute_routes | API key or OAuth; pairwise; Korean coverage not established; Google [coverage table](https://developers.google.com/maps/coverage) does not list Korean driving/walking directions as supported |
| [naeryeo](https://github.com/GyeongHoKim/naeryeo) | Korean transit | CLI/MCP using ODsay | Alternative implementation; credentials, deployment, license and response contract to verify |

The ChatGPT Plugin Directory search did not identify a directly usable routing plugin. This is not an exhaustive finding. Native map rendering and business search are not a documented machine-readable travel-time matrix API. Do not rely on them as a numerical routing provider without validating the runtime contract.

## Direct APIs where existing skills are insufficient

- [ODsay LIVE](https://lab.odsay.com/guide/releaseReference): Korean transit, route summaries including total time in minutes. Check walking/waiting components, temporal semantics, quotas and server IP restrictions.
- [TMAP pedestrian](https://tmap-skopenapi.readme.io/reference/%EB%B3%B4%ED%96%89%EC%9E%90-%EA%B2%BD%EB%A1%9C%EC%95%88%EB%82%B4) and [TMAP transit](https://transit.tmapmobility.com/docs/routes): Korean walking and transit alternatives; API credentials and terms required.
- [Kakao Mobility multi-destination](https://developers.kakaomobility.com/guide/navi-api/destinations) and [multi-origin](https://developers.kakaomobility.com/guide/navi-api/origins): up to 30 destinations or origins per request; compact route summaries. Prefer a supported batch endpoint over pairwise calls where authorized. Existing kakao-map skill does not document exposing these batch endpoints.
- [Mapbox Matrix](https://docs.mapbox.com/api/navigation/matrix/): up to 25 coordinates for standard profiles; driving-traffic has a lower limit. No transit.
- [Google Routes API](https://developers.google.com/maps/documentation/routes): computeRouteMatrix supports multiple modes with region-dependent coverage and different limits; separate from agent tools.
- Local offline providers (OSM routing, GTFS, r5py) remain an optional fallback, not initial deployment prerequisites.

## Proposed Distance Provider contract (draft)

Input: origin and destination IDs and WGS84 coordinates, participant mode, optional departure or arrival timestamp with timezone, and route policy.

Output: origin ID, destination ID, requested mode, provider ID, duration_seconds, distance_meters (nullable), status (ok / unreachable / unsupported / error), queried_at, time basis (scheduled / live / typical / unknown), and source/provenance. Distinguish missing routes from zero cost. Include estimated walk/transfer/wait components if available; never label estimates as measured routes. Do not combine meters and seconds.

A provider capability descriptor should indicate coverage, modes, matrix support and batch limits, credential requirements, time semantics, allowed caching and rate limits. The agent may select a provider at runtime, but the deterministic scripts should consume normalized records only. Group mixed-mode requests by provider/mode/time basis. Avoid logging personal addresses or credentials in public files.

## Proposed initial priorities

1. Validate Korean transit using korean-transit-route or naeryeo; explicitly test IP restriction from the intended execution environment.
2. Validate Korean driving using kakao-map and authorized Kakao batch API; confirm proxy permission before high-volume use.
3. Validate walking using TMAP; compare Mapbox as an alternative.
4. Validate Google Maps Experience agent tools / Mapbox MCP for international deployment.
5. Implement a local geographic distance baseline with no external calls.

## Acceptance tests

- Use public landmarks only. Compare a small fixed origin/destination set in Seoul against the corresponding official consumer route results; record timestamps, discrepancies, and source.
- Test pairwise vs batch consistency, coordinate order, units, unreachable/unsupported/error handling, mixed-mode requests, and near-identical origins.
- Verify time-specific routing support and distinguish current from requested arrival-time estimates.
- Measure API requests, billable route elements, latency and model tokens; never send full route geometries to the model unless needed.
- Review API terms, data retention, third-party proxy policies, dependency licenses, and supported agent execution environments before making any provider a required dependency.

## Algorithm reuse

Distance acquisition and optimization are separate concerns. Evaluate [Halfway](https://github.com/georgebastille/halfway-app), [rendezvous-mcp](https://github.com/forgesworn/rendezvous-mcp), and established optimal meeting point / equitable facility location / multi-objective search methods. Reuse compatible implementations only after source and license review. Candidate search must respect a bounded route-query budget and report approximation limits.
