# Keyless routing feasibility in ChatGPT — 2026-12-01

Exploratory, not a released Skill or provider adoption. User-side CLI and user-supplied map API keys were not used. Current ChatGPT's web URL reader failed to retrieve JSON endpoints, and the sandbox Python HTTP requests failed at DNS resolution. The connected Firecrawl plugin (live scrape, maxAge=0) returned HTTP 200 and JSON for the following public-coordinate queries. Firecrawl consumes account credits and is an additional dependency; availability to all ChatGPT users and automatic skill invocation are unverified. Public-service terms and quotas still apply. No bulk benchmark.

## Inputs

Coordinates (latitude, longitude): Gangnam (37.4979, 127.0276), Jeongja (37.3674984, 127.108454), Cheonggyesan Entrance (37.4482234, 127.0547415), Yangjae Citizens' Forest (37.47002, 127.03842), Pangyo (37.39493, 127.11116), approximate geographic midpoint (37.4327, 127.0680). Coordinates are representative test points, not necessarily station entrances. All are public locations.

## Transit

Endpoint: https://daero.duckdns.org/api/plan/coords?fromLat=...&fromLon=...&toLat=...&toLon=...&time=14:00&alternatives=1

Provider snapshot; time=14:00, no explicit calendar date parameter used. Six requests, found=true, no transfers, Sinbundang Line. Returned durationMin (minutes), not live observed trips.

| Destination | Gangnam | Jeongja | Mean | Population SD | Max |
|---|---:|---:|---:|---:|---:|
| Yangjae Citizens' Forest | 13 | 13 | 13 | 0 | 13 |
| Cheonggyesan Entrance | 18 | 12 | 15 | 3 | 18 |
| Pangyo | 23 | 4 | 13.5 | 9.5 | 23 |

The provider's minute duration and displayed arrival differ by one minute on some records; use durationMin consistently and validate semantics. The 14:00 sampled transit winner is Yangjae Citizens' Forest. No global optimality. An independent station-to-station running-time table (https://pat.im/1834, 2026-09-28 timetable) gives Jeongja to Gangnam/Yangjae Citizens' Forest/Cheonggyesan/Pangyo = 17/12/9/3 min respectively; assuming symmetric additive running times, Cheonggyesan is the static running-time midpoint (8 vs 9 min). Waiting and access can change the ranking.

## Driving

Endpoint: https://k-skill-proxy.nomadamas.org/v1/kakao-mobility/directions?origin=lon,lat&destination=lon,lat&priority=TIME

All four requests returned result_code=0. Extract routes[0].summary.duration (seconds) and distance (meters).

| Destination | Gangnam seconds/meters | Jeongja seconds/meters |
|---|---|---|
| Cheonggyesan Entrance | 1186 / 6910 | 1434 / 15466 |
| Geographic midpoint | 1388 / 9006 | 1108 / 10946 |

Traffic time basis is not independently verified. Only two destinations were evaluated, neither is globally optimal. Cheonggyesan is marginally fairer; the midpoint has lower mean and max.

## Walking

Endpoint: https://routing.openstreetmap.de/routed-foot/route/v1/driving/{origin_lon},{origin_lat};{dest_lon},{dest_lat}?overview=false

The routed-foot instance is the pedestrian profile even though the URL segment is driving. All four returned code=Ok; routes[0].duration seconds, distance meters.

| Destination | Gangnam seconds/meters | Jeongja seconds/meters |
|---|---|---|
| Cheonggyesan Entrance | 5655.9 / 7069.7 | 10016.6 / 12510.6 |
| Geographic midpoint | 7319.7 / 9149.4 | 8317.3 / 10386.8 |

Midpoint snapped to Cheonggyesan-ro about 9 m from requested coordinate. Better fairness among two evaluated points; not an assessed meeting venue or a safe/accessible public meeting area.

## Next steps

- Verify actual skill packaging and tool dependencies in ChatGPT, not a CLI. Firecrawl is a proof of access, not a required production provider yet.
- Prefer compact structured responses and shared per-request caching; 14 successful route requests in this exploratory test, not an acceptable scaling benchmark.
- Implement a deterministic scoring and region extraction baseline; A–D not fully executed in this test. Compare time-of-day scenarios, provider quality, permissions, license, and API quota before adoption.
- Retain an offline static-data option for routing without paid plugin calls. Do not use public demos for systematic or bulk queries.
