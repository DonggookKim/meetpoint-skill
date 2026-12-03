# Cloudflare Python Workers runtime PoC

고정된 지하철 입력으로 Python Workers의 원본 MeetPoint 엔진 호환성 및 CPU/Wall time을 검증한다. 이후 실험에서 모듈 초기화와 고정 입력 MCP Tool을 추가했다. 인증, 가변 입력 및 알고리즘 변경은 아직 범위 밖이다. MCP Server가 유일한 사용자 실행 경로이며 main 병합 후 배포한다. 범용 지원은 #23에서 개발 중이다.

## Cloudflare Dashboard Git 연동

1. Workers & Pages → Create application → GitHub → DonggookKim/meetpoint-skill 선택.
2. Worker로 생성 (Pages 프로젝트 아님). Worker name: `meetpoint-skill`.
3. Build 설정: Git branch `main`, root directory `serving/cloudflare`, build command `python prepare_runtime.py`, deploy command `uv run pywrangler deploy`. Non-production/preview branch builds 끄기.
4. Build environment variable `SKIP_DEPENDENCY_INSTALL=true` (자동 패키지 설치 건너뛰고 uv가 deploy 시 설치), 필요 시 `PYTHON_VERSION=3.13`.
5. Save and Deploy. UI에서 브랜치 변경이 초기 생성 화면에 없다면 먼저 설정 가능한 빈 Worker를 만든 후 Settings → Builds에서 Git 연동 및 브랜치/경로를 지정하고 재빌드한다. main 자동 배포를 사용한다(사용자 변경 확인). 리뷰된 main 병합 후 Deployments → View Build History에서 새 빌드의 브랜치와 커밋을 확인한다.
6. 배포 URL의 /ping부터 아래 순서로 호출. Cloudflare 계정/플랜은 직접 변경하지 않는다.

Docs: https://developers.cloudflare.com/workers/ci-cd/builds/ ; https://developers.cloudflare.com/workers/ci-cd/builds/configuration/ ; https://developers.cloudflare.com/workers/languages/python/packages/

## Local CLI

Node.js 및 uv 설치 후:
```sh
cd serving/cloudflare
python prepare_runtime.py
uv sync
uv run python local_benchmark.py --stage all > local.json
uv run pywrangler dev
# Dashboard Git 연동 대신 직접 배포할 경우만:
# uv run pywrangler login
# uv run pywrangler deploy
```

## Test

```sh
BASE=https://YOUR-WORKER.YOUR-SUBDOMAIN.workers.dev
mkdir -p results
for stage in ping environment assets graph routes recommend; do
  curl -sS -w '\nHTTP %{http_code} time %{time_total}s\n' "$BASE/$stage" -o "results/$stage.json"
done
curl -sS -w '\nHTTP %{http_code} time %{time_total}s\n' "$BASE/recommend?weight=raw" -o results/recommend-raw.json
```

- /ping: Python 진입
- /environment: Python 및 NetworkX import
- /assets: 원본 파일 SHA-256 확인
- /graph: 원본 그래프 로딩
- /routes: 4명 최단 경로, 전체 대상 비용 확인
- /recommend: 원본 meetpoint.run() 직접 실행, A–D 및 비교 digest

고정 입력: 사당/야탑/왕십리/군자, transit, sample reference, slack 0.2. Raw/adjusted 옵션. 상권 검색은 하지 않음. 원본 scripts/assets를 커밋에 중복 저장하지 않고 prepare_runtime.py가 매 빌드마다 검증하고 staging. NetworkX 3.7 고정. 원본 엔진을 바꾸지 않는다.

## Acceptance

기준: 801 nodes / 1900 edges / 659 targets / 659 complete / 4 shortest path calls; A/C/D ok, B partial (현재 동일 입력 CPython 실험). CPython adjusted ranking digest aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4; raw ebcdf3785826b3a84ca389b223ad1e308ee4998ba20f64f90a80588268eb7e95. Digest 차이는 원본 결과와 부동소수점 등을 확인. 엔진/데이터가 바뀌면 baseline 재생성.
각 단계 5~10회 반복, dashboard Observability Logs CPU time / Wall time, HTTP status, client latency 기록. Python perf_counter는 Workers에서 CPU 계산 중 갱신되지 않을 수 있으므로 0ms도 정상 CPU 측정값으로 해석하지 않는다. isolate_calls는 관측된 모듈 호출 수이지 cold-start 보장 아님.
로컬 dev 성공과 Cloudflare Free 실제 CPU 제한 성공을 구분. 배포 실패, import 실패, asset 누락, CPU 초과 (1102) 별도 기록. Worker endpoint는 공개 접근 가능하며 고정 입력만 처리; 테스트 완료 후 삭제 또는 접근 보호.

## Split execution experiment (PR #22)

Module initialization now preloads NetworkX and the immutable graph/catalog. Legacy endpoints remain as controls (they still reload graph for /graph, /routes, /recommend). New endpoints:
- GET /split/ready: initialized graph, catalog, NetworkX.
- GET /split/dijkstra?origin=A&weight=adjusted: one original shortest path calculation, return node distance vector.
- GET /split/route?origin=A&start=0&count=32: one original provider calculation plus target cost slice. A/B/C/D map to the fixed origins. count=659 tests full vector.
- POST /split/costs?origin=A&start=0&count=32: project supplied node distance vector to target costs, no Dijkstra. Body: source_commit, weight, node_distances.
- POST /split/evaluate?start=0&count=32: body source_commit, weight, costs (four A/B/C/D slices in fixed catalog order). Original Evaluation, returns compact mean/sd/maximum rows.
- POST /split/search: body source_commit, weight, costs (four full vectors). Original run_target_search, ranking projection only. Caller-supplied costs are an experimental input, not authenticated production results.
- GET /split/prepared: original graph provider and run_target_search on preinitialized graph, ranking only.

Weights in query and body must match. All stage responses identify the checkout commit. Vector order is fixed by sorted graph node IDs / catalog order. No cross-request in-memory session, no persistent state, no MCP, no production auth. Keep fixed test inputs; split search does not create commercial regions or route details. B continuation deferred until measurements. CPU/Wall times from Dashboard, not Python timer. Local parity: python prepare_runtime.py && uv run python test_split.py.

## Fixed-input MCP plugin PoC

`https://meetpoint-skill.donggookkim7.workers.dev/mcp` exposes one read-only `recommend_fixed` tool, which executes `split/prepared` and returns actual compact ranking/cost rows and source commit/hash. Stateless JSON Streamable HTTP subset (2025 protocol versions, initialize, initialized notification, ping, tools/list, tools/call; no SSE, sessions, auth, batches, arbitrary origins or side effects). This is a test adapter, not a production/general MCP server. Public endpoint; no personal input, optional non-sensitive nonce only.

Local: `python prepare_runtime.py && uv run python test_mcp.py`. Live: use MCP Inspector to initialize/list/call after deployment. ChatGPT Plugins → + → Add custom MCP server, if available under account/workspace policy. Use HTTPS /mcp and no authentication for this fixed public fixture. Test High then Instant with explicit plugin mention. The separate `plugin-poc/` directory contains portable manifest, mcp.json and skill; ZIP its contents at archive root to try manual import. A raw remote declaration may be Desktop only; web/mobile use may require a registered app mapping or eligible custom MCP connection. Do not override the original MeetPoint package. No app ID guessed. For personal accounts without remote connection, consider a Sites-hosted tool bridge separately.

Docs: https://developers.openai.com/plugins/deploy/connect-chatgpt ; https://developers.openai.com/plugins/build/plugins .

## Adoption decision (2026-12-02)

Fixed-input MCP PoC accepted as evidence for the supported remote execution path. See [execution/release process](../../docs/EXECUTION_AND_RELEASE.md) and [#23](https://github.com/DonggookKim/meetpoint-skill/issues/23). General support is pending. User reports deployment now follows main. Verify the actual source commit after each merge. Skills-only distribution is retired.

## General MCP Phase 2 preview (#23)

For current tool selection, ordinary vs developer output, golden prompts and direct connection refresh, see [MCP user experience](../../docs/MCP_USER_EXPERIENCE.md) (#29/#30). The fixed-input section above is historical: `recommend_fixed` is now explicit regression only; ordinary requests always use `recommend`, including the fixed four stations. The portable package metadata and skill are independent of the directly connected App configuration.

General recommend is deployed and passed direct HTTP MCP tests on 2026-12-02; the first user-reported native Instant E2E passed after tool refresh, but schema translation and response truncation required recovery calls. The existing public
fixed-input MCP remains available. The current development deployment explicitly sets
`MEETPOINT_ENABLE_GENERAL=true` in `wrangler.jsonc` so Git-linked builds do not reset
it. `keep_vars: true` preserves additional dashboard-managed runtime variables.
This is a developer test deployment, not production acceptance or authentication.
Access policy, input/privacy controls and measured CPU/response limits remain open.
For a fixed-only deployment override the config to disable general execution.

`recommend` takes the existing Phase 2 station input fields: 2–30 origins with unique
IDs, transit mode, station name and/or station_target_id, optional verified coordinates,
raw/adjusted graph_weight, response_detail (compact by default, full for debugging), mean_slack/mean_cap/reference_policy/reference_size/
refinement_budget/top_k/max_cost, meeting radius and bounded commercial search options.
Recommend transport additionally limits the UTF-8 request body to 8192 bytes, IDs/names,
numeric values and commercial category strings/count. Other providers, nonstation
origins, arbitrary costs and commercial evidence in this tool are rejected explicitly.
There is no station substitution or local fallback. The advertised origin item is a flat object (required id and mode); station identity and paired-coordinate requirements remain enforced by server validation, rather than anyOf/dependentRequired which can hide fields in ChatGPT tool translation.

The response is JSON in MCP text content. The envelope includes schema_version, status, source_commit, runtime/manifest hash, dataset asset hashes, request_id, test_nonce, ranking_sha256 and response_detail. The ranking hash always comes from the original full engine result.

- Default response_detail=compact: result.methods keeps all method diagnostics except search_seconds and C's exhaustive reachable_target_ids, with ordered ranked_target_ids instead of duplicated region/evaluation objects. result.meeting_regions contains every unique returned ranked target once (target_id, target_name, region_id, costs aligned with result.origins, mean/sd/maximum in result.unit, initial commercial_status). Resolve each method's ordered IDs against this table; no ranks or costs are rounded or dropped. Includes resolved origin IDs/stations, graph summary, reference/cap and sample count, benchmark when present, complete commercial search plan and stage, signed context when configured. Route node paths, per-cost source fields, full catalog/graph metadata, sample IDs and other debug details are omitted by design.
- Explicit response_detail=full: unchanged original complete result under result, including route paths, source records and exhaustive reachability IDs. For explicit developer diagnostics only; can exceed ChatGPT response limits. Each invocation runs the engine and has a new request_id; the previous full result is not stored. Do not rerun recommend merely to obtain omitted debug fields in normal recommendations.

The commercial token is issued using the original full result before the response projection. Patch correlation and search plan are unchanged. Join commercial_patch by exact region_id; in compact mode display the new commercial status/coverage alongside the existing target row (do not change costs or ranks). Timing fields are not CPU measurements. Compact reduces duplicates but no universal client response-size guarantee is made for maximum origins/top_k/budget.

The original orchestrator now accepts an optional prepared transit_graph; direct developer CPython
callers and algorithms are unchanged. The runtime manifest was regenerated for that
source change. Commercial evidence is collected separately using native web search.
The separate attach_commercial operation uses a signed, stateless S1 commercial context; see below. No new storage infrastructure is required.

Local regression (Python 3.13, NetworkX 3.7):
```sh
cd serving/cloudflare
python prepare_runtime.py
uv run python test_mcp.py
uv run python test_split.py
uv run python test_general_mcp.py
uv run python test_commercial_mcp.py
```

Full-result parity compares original direct CPython output to actual MCP output, excluding
only method search_seconds. Fixed raw/adjusted digests, alternate origin combinations,
sample/benchmark, configurable options, same station, explicit identity and error/gating
cases are covered by tests. Actual current-main CI results, Worker CPU/wall time, full-response
size and High/Instant client compatibility must be verified before release.

## Commercial MCP handoff (#23)

MEETPOINT_ENABLE_GENERAL=true is managed in wrangler.jsonc. Set **Worker runtime secret**
MEETPOINT_COMMERCIAL_SIGNING_KEY to a cryptographically random value (at least
32 UTF-8 bytes; e.g. generate 32 random bytes as hex locally). Never commit it,
include it in a tool argument, expose it to GPT or log it. Set in Worker Settings
→ Variables and Secrets as a Secret (not Text and not a build variable); deploy the configuration. Wrangler preserves encrypted Worker secrets across ordinary deployments. Do not place the signing key value in Git, including test keys for the deployed public endpoint. Without a valid
secret the previous recommend continues unchanged and attach_commercial is hidden.
This secret authenticates server-issued context, **not users or web facts**.
Access control/rate limits remain a separate requirement; keep tests controlled.

1. Call recommend. With the secret configured, its envelope additionally contains
   commercial_context {token, expires_at_unix, version}. Retain the result
   as received (compact by default). The token is opaque to the client, not encrypted; copy verbatim.
2. Search only its commercial_search_plan using native ChatGPT web search. Supply
   observations with source URLs, no guessed coordinates. Never use fixture as live evidence.
3. Call attach_commercial with context_token and commercial {evidence_kind, searches,
   observations}. No full result, cost vectors, rankings, or modified plan accepted.
4. Match source_commit, dataset_sha256, request_id and ranking_sha256 to the original
   envelope (dataset.sha256). Use commercial_patch by exact region_id (compact row region_id or full row region.region_id)
   and replace the commercial assessment and commercial_stage only. Never replace travel rankings or route details. The patch
   covers all selected regions; unsearched regions remain unknown. Repeat calls replace
   evidence (send cumulative evidence if desired); no server-side session is stored.

The token binds the exact engine revision, dataset hash, request/ranking identity,
selected station targets, allowed search subset, S1 radius, purpose and categories.
HMAC-SHA256 and a 60-minute lifetime protect against altered client context; key
rotation invalidates previous tokens. On stale/expired context, recommend again.
The server reconstructs only the original S1 regions from the pinned station catalog
and runs original phase2_orchestrator.attach_commercial; it never re-routes or fetches
URLs. A future region-provider change requires explicit token-contract review.

Limits: 32,768 token characters, 100 search rows, 200 observations, bounded strings,
128 KiB UTF-8 HTTP body for enabled attach_commercial only (other MCP requests 8 KiB).
The provider validates query/category/region associations, coordinates and radius.
Explicit fixture data remains labeled, never a real recommendation. Source-linked
web claims are not independently verified. No combined commercial score or ranking.
Errors are MCP isError with codes including commercial_context_invalid,
commercial_context_expired, commercial_context_stale, commercial_region_not_planned,
and invalid_input. Actual Worker and ChatGPT native-tool end-to-end verification
remain required before production acceptance.


## Preview-only performance debug tools (#34)

Free-plan CPU optimization precedes Commercial architecture changes (#32). These probes do not optimize the engine, do not change MCP schemas, and do not establish compliance with the 10 ms nominal limit. CPU values are **not** measured by Python timers. The top-level `previews` block configures Cloudflare Worker Previews (Wrangler >=4.135.0), matching Git-linked Workers Builds' `npx wrangler preview` command. Do not use `env.preview` or a separate named Worker. Production defaults to debug=false; the debug path returns 404 unless both environment flags and a separate >=32-byte runtime secret match. Existing production endpoints are unchanged.

### Configure Preview secrets (operator, one-time)

In Workers & Pages > meetpoint-skill > Settings > Variables and secrets, select **Previews Base**, not Production, and add a random secret `MEETPOINT_DEBUG_TOKEN` (at least 32 bytes). Do not copy production credentials. Optionally set a separate Preview-only `MEETPOINT_COMMERCIAL_SIGNING_KEY` for signing-cost parity. Base secrets apply to newly created Previews; for an existing Preview set the secret on that Preview individually. Keep the same debug token in your local environment for the benchmark client, never commit or paste it into logs.

Equivalent CLI commands from an authenticated checkout in `serving/cloudflare` (interactive secret input):

```sh
npx wrangler@4.170.0 preview base-config secret put MEETPOINT_DEBUG_TOKEN
# For an already-existing Preview instead:
npx wrangler@4.170.0 preview secret put MEETPOINT_DEBUG_TOKEN --name <preview-name>
```

### Deploy and smoke test

Git-linked Preview builds use the existing build command `python prepare_runtime.py` and deploy command `npx wrangler preview`; no dashboard command change required. Push a non-production branch containing the fixed `previews` config. Main continues to use the existing Production deployment command. A retry of an old failing commit will not pick up this fix. Read the actual Preview URL from the build output, PR deployment comment, or Dashboard; do not guess its name. The URL must look like `<preview-name>-meetpoint-skill.donggookkim7.workers.dev` (or an immutable deployment URL with that suffix). Preview URLs are public by default; debug endpoints still require the separate token. Existing preview MCP is publicly reachable like the original PoC. Delete the Preview after experiments if not needed.

For a manual test from the intended non-production branch, use the same commands as the build (with authenticated Wrangler, required Python dependencies installed):

```sh
cd serving/cloudflare
python prepare_runtime.py
npx wrangler@4.170.0 preview --name perf-debug
```

Use the actual returned Preview URL for the benchmark; the following host is an example only:

```sh
python remote_benchmark.py run --base https://perf-debug-meetpoint-skill.donggookkim7.workers.dev --repeat 1 > benchmark.json
# Repeat 5–10 only after first smoke and review of CPU/quota.
python remote_benchmark.py join benchmark.json invocations.json > benchmark-report.json
```

The CLI accepts only HTTPS hosts within the exact MeetPoint Preview hostname family, rejects production and redirects, and verifies authenticated preview ping before running the workload. It first checks authenticated /debug/ping, then calls the real /mcp recommend (fixed four stations, compact, budget 2) and the stage probes. It sends no real user inputs. Collect Cloudflare Observability > Events/Invocations JSON for the specific Preview and run time, including failed invocations; $metadata.rayId, $workers.cpuTimeMs, $workers.wallTimeMs, $workers.outcome, scriptVersion are needed. Join matches unique Ray IDs (missing/ambiguous are explicit); for missing IDs e.g. network failure use the debug ID start log and request ID manually. Export enough rows (dashboard can truncate). Do not upload raw headers publicly. Report contains only selected fields. CPU time is null until joined; no on-request remaining CPU claim. Debug logging, input parsing and response serialization are included in invocation CPU, and stage costs are not additive. Cold/warm variation and CPU-limit errors must be recorded. Small samples' P95/P99 are descriptive only.

| Debug POST path | Workload |
| --- | --- |
| /debug/ping | Debug overhead/control |
| /debug/engine | Existing recommend execute + envelope encoding; not exact MCP serialization |
| /debug/split/dijkstra, /route, /costs, /evaluate, /search, /prepared (under /debug/split/) | Original split probes, fixed origins; vector transport included |
| /debug/parse | Parse 1–8 synthetic 15-POI pages |
| /debug/commercial | Existing attach_commercial on fixed synthetic regions, no engine rerun |
| /debug/fetch | Fetch 1–8 identical immutable public GitHub raw fixture pages, sequential/parallel, read bytes and verify contents |
| /debug/integrated | Original engine + local synthetic evaluation |
| /debug/integrated_http | Original engine + fixture HTTP + evaluation |

All fixtures are labeled fixture and cannot be submitted to production through these paths. External fetch is restricted to the exact deployed commit's fixture path, no arbitrary caller URLs, redirects, or keys. This measures real HTTP transport to GitHub, not Kakao/NAVER latency. Cache-control request is advisory; upstream cache state unknown. Per-call timeout is best effort; CPU limit can terminate a request before a result is emitted. Integrated path does not include full production MCP projection/signing/serialization, so it is directional rather than an exact B1 measurement. No actual provider chosen. No CI or Cloudflare result is asserted before observed.

Local tests: `python prepare_runtime.py && python test_debug_probe.py` (same Python/NetworkX pin as existing tests). Docs: https://developers.cloudflare.com/workers/previews/configuration/ ; https://developers.cloudflare.com/workers/runtime-apis/fetch/ ; https://developers.cloudflare.com/workers/observability/query-builder/
