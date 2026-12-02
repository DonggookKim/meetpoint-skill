# Cloudflare Python Workers runtime PoC

고정된 지하철 입력으로 Python Workers의 원본 MeetPoint 엔진 호환성 및 CPU/Wall time을 검증한다. 이후 실험에서 모듈 초기화와 고정 입력 MCP Tool을 추가했다. 인증, 가변 입력 및 알고리즘 변경은 아직 범위 밖이다. 기존 Skill/Plugin 배포와 분리된 실험용 Worker이며 병합 없이 배포한다.

## Cloudflare Dashboard Git 연동

1. Workers & Pages → Create application → GitHub → DonggookKim/meetpoint-skill 선택.
2. Worker로 생성 (Pages 프로젝트 아님). Worker name: `meetpoint-skill`.
3. Build 설정: Git branch `experiment/cloudflare-python-worker`, root directory `serving/cloudflare`, build command `python prepare_runtime.py`, deploy command `uv run pywrangler deploy`. Non-production/preview branch builds 끄기.
4. Build environment variable `SKIP_DEPENDENCY_INSTALL=true` (자동 패키지 설치 건너뛰고 uv가 deploy 시 설치), 필요 시 `PYTHON_VERSION=3.13`.
5. Save and Deploy. UI에서 브랜치 변경이 초기 생성 화면에 없다면 먼저 설정 가능한 빈 Worker를 만든 후 Settings → Builds에서 Git 연동 및 브랜치/경로를 지정하고 재빌드한다. main의 자동 배포를 켜지 않는다. 설정 저장 후 실험 브랜치의 새 커밋으로 신규 빌드를 유발한다. 이전 main 빌드의 Retry는 최신 설정을 사용하더라도 대상 커밋이 원하는 브랜치인지 확인해야 한다. Deployments → View Build History에서 새 빌드의 브랜치와 커밋을 확인한다.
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

Fixed-input MCP PoC accepted as evidence for the supported remote execution path. See [execution/release process](../../docs/EXECUTION_AND_RELEASE.md) and [#23](https://github.com/DonggookKim/meetpoint-skill/issues/23). General support is pending. Existing deployment remains an experimental branch.


## General Phase 2 MCP development preview (#23)

This branch implements the general `recommend` tool; **not deployed or accepted yet**.
The fixed `recommend_fixed` tool and existing HTTP probes remain unchanged in purpose.
The new tool is hidden from tools/list and rejected by tools/call unless the Worker
environment binding `MEETPOINT_ENABLE_GENERAL` is exactly the string `true`.
This is a feature gate, not authentication. Do not enable it on the public PoC
or change the existing deployment branch. First establish a protected preview
and verify an access policy compatible with the intended MCP client. No paid plan
or extra storage/queue is needed for the initial test.

### Request and result

Use the original Phase 2 names (not the fixed tool's `weight`):
```json
{
  "origins": [
    {"id":"a","station":"홍대입구역","mode":"transit"},
    {"id":"b","station":"강남역","mode":"transit"},
    {"id":"c","station":"정자역","mode":"transit"}
  ],
  "graph_weight":"adjusted",
  "reference_policy":"sample",
  "mean_slack":0.2,
  "top_k":5
}
```

- Optional workflow/provider/target_provider must be target_catalog/subway_etl_graph/station.
  Origins retain input order and IDs; the original resolver handles station names,
  station_target_id and optional verified coordinate pairs. Only explicit transit
  stations are supported by this remote path. Other original providers remain in Standalone.
- Existing search options: graph_weight, reference_policy, mean_slack, mean_cap,
  reference_size, refinement_budget, top_k, max_cost, meeting_radius_m,
  commercial_region_budget, commercial_purpose, commercial_categories.
  An explicit reference requires a mean_cap; benchmark cannot be combined with a mean_cap.
  Existing engine defaults and bounds are used; transport adds bounded text lengths,
  at most ten commercial categories and an 8 KiB UTF-8 request body limit.
  No client-supplied route costs, prepare_only or commercial evidence in this tool.
- MCP text content is a JSON envelope (schema_version "1") containing source_commit,
  runtime, dataset (snapshot ID, upstream commit, staged manifest digest and asset digests),
  deterministic request_id (request + optional test_nonce digest), test_nonce,
  ranking_sha256 (existing projection), and result (unabridged original Phase 2 result).
  Timing values are measurements from the engine, not Worker CPU metrics.
  No successful status is fabricated for failed execution. A successful envelope may
  contain partial or unsupported methods. Errors carry isError=true, code, reason and
  original ProviderError details where applicable. Do not substitute fixed inputs.
- Original phase2_orchestrator.run(request, transit_graph=GRAPH) uses the existing
  preinitialized graph/catalog and a fresh GraphDistanceProvider per request.
  The Standalone call run(request) still loads its own graph. No search logic is copied.
- Meeting regions, route_details, commercial_search_plan and initial commercial_stage
  are included. Native web search is a separate stage; without evidence the original
  commercial assessments stay unknown. A remote attach_commercial endpoint is
  deliberately deferred until a trustworthy original-result handoff is designed.
  Do not rerun routing merely to attach commercial evidence.
- Application logs for this tool contain only revision, tool name and success/error
  code, not origins, nonce or request content. Review platform access/logging and
  abuse controls before exposing arbitrary input. Feature gate alone is not sufficient.

### Local regression and deployment gates

```sh
python tools/build_runtime_manifest.py --check
python serving/cloudflare/prepare_runtime.py
cd serving/cloudflare
uv run python test_mcp.py
```

The existing Python tests workflow includes a separate CPython 3.13 / NetworkX 3.7
MCP regression job. It compares the entire original result, excluding search_seconds,
and checks the existing raw/adjusted ranking digests, arbitrary station combinations,
reference policies, duplicate/ambiguous/missing stations, unsupported modes, schema
bounds and default-disabled behavior. It also checks that the prepared graph is reused.
Actual Worker CPU/Wall, response size and MCP client limits still need measurement;
a large top_k/participant combination can produce a large full response. Do not
silently truncate results. Test protected preview with the exact source commit,
then High and Instant; Free client acceptance remains separate.
