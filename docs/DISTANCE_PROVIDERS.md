# Distance Provider research

Research snapshot: 2026-12-01. All external providers below are candidates, not tested dependencies. No credentials, live route calls, or installation tests were performed.

## Eligibility gate: ChatGPT and no end-user API key

The target is ChatGPT, not Codex or a user-installed CLI. No mandatory end-user key, local secret file, or local executable installation. Operator-managed public services may qualify only if their terms permit the intended calls and ChatGPT can access structured results. Keyless does not mean unrestricted or production-ready. ChatGPT native skill availability and public plugin packaging are distinct; verify supported surfaces against [official documentation](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) and [plugin architecture](https://developers.openai.com/plugins/concepts/plugins).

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
- Local offline providers (OSM routing, GTFS, precomputed matrices) are now high-priority candidates if their data can be bundled and processed within ChatGPT. r5py is a possible development-time matrix generator, not a required user runtime.

## Proposed Distance Provider contract (draft)

Input: origin and destination IDs and WGS84 coordinates, participant mode, optional departure or arrival timestamp with timezone, and route policy.

Output: origin ID, destination ID, requested mode, provider ID, duration_seconds, distance_meters (nullable), status (ok / unreachable / unsupported / error), queried_at, time basis (scheduled / live / typical / unknown), and source/provenance. Distinguish missing routes from zero cost. Include estimated walk/transfer/wait components if available; never label estimates as measured routes. Do not combine meters and seconds.

A provider capability descriptor should indicate coverage, modes, matrix support and batch limits, credential requirements, time semantics, allowed caching and rate limits. The agent may select a provider at runtime, but the deterministic scripts should consume normalized records only. Group mixed-mode requests by provider/mode/time basis. Avoid logging personal addresses or credentials in public files.

## Revised priorities (validation, not adoption)

| Priority | Candidate | End-user key | Qualification |
| --- | --- | --- | --- |
| P0 | Local geographic distance, bundled coordinates | None | Offline baseline |
| P0 | Bundled subway graph or matrix; [korea-mcp](https://github.com/Leegwangwoon/korea-mcp), [korea-isochrone-map](https://github.com/helloGoni/korea-isochrone-map) | None for routing core | Reuse data/algorithm rather than CLI or keyed map UI; verify licenses, accuracy and packaging |
| P0 | [daero](https://daero.duckdns.org/) | None documented | GTFS snapshot, pairwise route API, rate limits; check availability, coverage, use permission and ChatGPT access |
| P0 conditional | k-skill Kakao proxy | None | Geocoding and driving, pairwise; personal-use limits and no bulk collection; obtain permission for intended integration before public release |
| P1 conditional | [FOSSGIS OSRM](https://routing.openstreetmap.de/about.html) / [Valhalla](https://valhalla.github.io/valhalla/start/introduction/) | None for public demo | Walking/driving; public fair-use, no heavy usage; operator approval/acceptable capacity and Korea accuracy required |
| Hold | ODsay, korean-transit-route, naeryeo, TMAP, direct Kakao, Mapbox and Google Maps API | Required credential in documented configuration | Not mandatory dependencies; reconsider only with authorized operator-managed integration that does not require a user key |

### k-skill source findings

- [kakao-map SKILL.md](https://github.com/NomaDamas/k-skill/blob/main/kakao-map/SKILL.md) is a CLI instruction stub using npx; do not require that CLI in ChatGPT. Its disclaimer limits automated collection to personal, non-organizational lookup and prohibits systematic/bulk crawling.
- [kakao-map instruction.md](https://github.com/NomaDamas/k-skill/blob/main/kakao-map/instruction.md) documents hosted GET endpoints, one origin/destination, routes[0].summary.duration (seconds), distance (meters), five-minute default cache and documented default 60 requests/minute. The quota is shared; this is not permission to consume it. No matrix endpoint documented.
- [korean-transit-route instruction.md](https://github.com/NomaDamas/k-skill/blob/main/korean-transit-route/instruction.md) calls ODsay directly with ODSAY_API_KEY and IP allowlisting. Only geocoding is keyless through the proxy. Exclude transit skill from the keyless default.
- No live route calls, performance tests or ChatGPT network execution tests completed. Source review is not deployment verification.

## Acceptance tests

- Use public landmarks only. Compare a small fixed origin/destination set in Seoul against the corresponding official consumer route results; record timestamps, discrepancies, and source.
- Test pairwise vs batch consistency, coordinate order, units, unreachable/unsupported/error handling, mixed-mode requests, and near-identical origins.
- Verify time-specific routing support and distinguish current from requested arrival-time estimates.
- Measure API requests, billable route elements, latency and model tokens; never send full route geometries to the model unless needed.
- Review API terms, data retention, third-party proxy policies, dependency licenses, and supported agent execution environments before making any provider a required dependency.

## Algorithm reuse

Distance acquisition and optimization are separate concerns. Evaluate [Halfway](https://github.com/georgebastille/halfway-app), [rendezvous-mcp](https://github.com/forgesworn/rendezvous-mcp), and established optimal meeting point / equitable facility location / multi-objective search methods. Reuse compatible implementations only after source and license review. Candidate search must respect a bounded route-query budget and report approximation limits.
