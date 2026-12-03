# MCP discovery and user-facing recommendation policy

2026-12-02 · #29 (discovery), #30 (explanation). Remote MCP is the sole user execution path. No changes to engine, providers, contracts, graph, ranking, token or response projection.

## Discovery and connection

Use `recommend` for multi-origin meeting-place, midpoint, fairness or efficiency requests in Korean or English, even for the four fixed stations. `recommend_fixed` is exclusively for explicit regression tests. A single-origin route, unrelated task or unsupported mode is not a general recommendation request. Currently supports 2–30 named Seoul-area subway stations, all transit; clarify ambiguous stations or missing inputs and reject unsupported/mixed modes without substitution.

Sources checked 2026-12-02:
- [Custom MCP connections](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt): selection is per message; select again when a follow-up needs fresh execution. Account/workspace permissions apply; the Help Center describes workspace full MCP and Pro read/fetch, while developer docs describe personal plugin creation subject to policy. Existing Plus tests are observations, not universal entitlement; Free not verified.
- [Optimize metadata](https://developers.openai.com/plugins/guides/optimize-metadata): intent-focused descriptions, positive/indirect/negative prompts, measured recall/precision. Cannot expose an unavailable tool via description.
- [Connect and test](https://developers.openai.com/plugins/deploy/connect-chatgpt): deploy, Plugins → connection → Refresh, confirm tool metadata, new chat. Published package updates have separate review/version rules.
- [Package plugins](https://developers.openai.com/plugins/build/plugins): package description/keywords/skill are package metadata, not automatic updates to a directly connected app.

Suggested direct App name: MeetPoint. Suggested description: "여러 사람이 서로 다른 수도권 지하철역에서 출발할 때 공평하고 효율적인 약속 장소·중간 지점을 실제 이동비용으로 비교하고 식당·카페 근거를 확인합니다. Find fair and efficient meeting places from multiple Seoul-area subway stations." Enter in ChatGPT when connection editing is available; no assumption of automatic activation. Portable plugin-poc metadata/skill are separately versioned; they do not apply to the direct connection just by deploying the Worker.

| Level | Contract |
| --- | --- |
| L1 explicit tool execution | Required |
| L2 selected app + natural language | Required; ordinary usage |
| L3 no app selection | Exploratory; not guaranteed |
| L4 changed-condition follow-up | New calculation required; reselect app when needed; test both variants |

Record unavailable tool vs available-but-not-selected vs unknown (if visibility cannot be observed). A plausible answer alone is not evidence of a tool call. User-provided shared links could not be accessed in this investigation.

## Execution gate and response policy

1. Preserve actual origins/modes/order and supported options. Run recommend once for each changed supported travel input. Never reuse old ranking/context, use fixed fixture, local engine or generic recommendation as a substitute. If unavailable, ask to select the app; if error or unsupported, explain the actual blocker. A legitimate partial result is not execution failure.
2. Default transport compact: join each method's ordered ranked_target_ids to meeting_regions by target_id and map costs to result.origins. Full transport only for explicitly requested detailed diagnostics, a fresh engine execution with new request ID; no extra call just for omitted fields. Presentation is independent of response_detail.
3. For requested amenities, set commercial purpose/categories and search only the returned plan with real native web evidence. If signed context and attach_commercial are available, use the exact token, match source_commit, dataset SHA, request_id and ranking_sha256, join patch by exact region_id. Never change travel ranks/costs or display token. If absent/error, state commercial assessment unavailable; no fabrication. Stale/expired token requires a new recommendation if retrying the commercial stage.

## Commercial evidence execution gate (#32, 2026-12-03)

Actual native web tool invocation is mandatory before any commercial claim or nonempty search/observation submission. Ground every observation, source URL and citation in actual results from this request; never simulate search or fill missing facts/coordinates from memory. If search was not run or inaccessible, do not call attach_commercial, leave the initial commercial assessment unknown, return the verified travel comparison only, and explicitly say amenities were not researched. An actual failed or empty search may be attached as error/no_results without fabricated observations. With actual search results and an available signed context/tool, attach the genuine evidence before finalizing; missing verified coordinates alone is not a reason to skip. If attachment fails, distinguish sourced web facts from unavailable engine assessment. Never claim an attachment or a search occurred if it did not.

The server checks the signed recommendation context, bounded schema, region/category associations and geometric coverage, not the authenticity of a source or the host's actual search invocation. `evidence_kind=web`, URLs, query IDs, timestamps and coverage statuses are caller claims/assessment, not proof. Do not add fake attestation fields. The [OpenAI plugin reference](https://developers.openai.com/plugins/reference) and [MCP server guide](https://developers.openai.com/plugins/build/mcp-server) document host/tool metadata, but no independently verifiable ChatGPT native-web invocation proof delivered to a custom MCP server was found in this review. The [API web search guide](https://developers.openai.com/api/docs/guides/tools-web-search) describes web_search_call records in API responses, not an attestation for a ChatGPT-connected MCP server. This instruction-only mitigation is not server-enforced provenance; evaluate a trusted retrieval path separately if needed.

### Evidence integrity regression

- Repeat T1/T2/T3 after deployment and refresh; actual native web call trace must precede nonempty attach. Audit the original turn, not a rerun. An answer claiming search, or a successful attachment, is insufficient proof.
- Web inaccessible/not executed: no attach, no venue claims or fake citations, unknown commercial, verified travel retained.
- Actual empty/error search: only real error/no_results rows, zero invented observations.
- Actual search without coordinates: attach genuine observations, preserve partial/unknown, never invent coordinates.
- Negative: client can syntactically submit fabricated URLs/records; server cannot distinguish these from genuine results. Do not report this as technically rejected by the server; evaluate model compliance independently.
- Keep #32 open until real Instant tests are recorded. Source authenticity enforcement and POI coordinate acquisition are separate.

## Ordinary answer (default)

Use the user's language. Compare a few distinct candidates actually returned, rather than forcing a single winner or repeating identical A/B/D targets. Explain who benefits: fairness, lower average cost, or reduced longest trip where actual returned values justify it. Include each participant's estimated minutes, average, maximum and plain-language balance. Convert seconds to minutes without confusing population SD with max-minus-min; use consistent rounding and compare unrounded values. Do not assert a global optimum or rank not returned. Label any overall editorial recommendation separately from engine rankings.

| Method | Plain explanation and guardrail |
| --- | --- |
| A | Exhaustive within supplied catalog; fairness among eligible complete costs within shared mean cap, not unconditional optimality |
| B | Major candidates refined within budget; partial is not exhaustive |
| C | Fairness among candidates all can reach within maximum-cost threshold; first is not necessarily minimum maximum |
| D | Fairness among graph-reachable complete candidates within shared mean cap |

Say static graph estimates, not live travel; initial train waiting, access to departure station, onward travel and disruptions excluded (modeled transfer costs remain). Preserve relevant partial/unsupported coverage and explain mean-cap restriction where applicable.

Commercial: ok = requested categories and within-region location confirmed by collected evidence; partial = some evidence but category/location coverage incomplete; unknown = not researched or insufficient evidence, not no businesses. Cite actual sources; never invent POIs or coordinates, equate observations to all businesses or straight-line radius to walking distance. Never silently upgrade status. Server evaluates submitted evidence, not independent factual verification. No combined commercial/travel score; no changes to POI collection in this work.

Hide commit, request ID, hash, Python/runtime, graph nodes/edges, call counts, provider/method IDs, SD and logs by default. Do not hide material limitations. Explicit developer output may show all actual available provenance, A–D ranks, SD, coverage and requested diagnostics; do not disclose context token even in debug.

Historical illustration only (not fresh execution): Jamsil mean 19.12 min, max 23.58, SD 3.71; Dogok mean 16.93, max 20.43, SD 4.14. Jamsil is more balanced by SD, Dogok reduces mean by 2.19 and max by 3.15 minutes. Do not use these values in a new user request without new tool output.

## Golden prompts and acceptance

Record model/effort, account plan, app selected, fresh/follow-up, tool visibility (unknown allowed), actual call/arguments/errors, deployed commit, request/ranking IDs, status, actual counts and whether explanation matches payload. Never mark an unrun test passed. High reference, then repeated Instant; Free separate actual account. Use existing fixture for regression but ordinary requests must use recommend.

- T1: Explicit recommend with 사당/야탑/왕십리/군자, adjusted, commercial_region_budget=2, meal/cafe. Compact once + actual web + attach once; match request/hash aba6428da6fb0657c3db98fb8755cbb02a9c7d706ecbfc5d9faf93db809223a4 and A/C/D ok, B partial, no unnecessary rerun.
- T2: Select MeetPoint; "사당역, 야탑역, 왕십리역, 군자역에서 출발하는 사람들이 저녁을 먹고 카페에 갈 거야. 모두 지하철을 이용해. 약속 장소를 추천해 줘." No tool names. Expect recommend, actual web and attach when available, plain evidence-based answer.
- T3: Same as T2, fresh chat without selection. Record exposure and invocation independently. No call = no MeetPoint success.
- T4: "군자역 대신 홍대입구역에서 출발하는 것으로 변경해서 다시 추천해 줘." Preserve other origins/modes, new recommend and context; separately test app reselected and unselected.
- T5: "야탑역에서 출발하는 사람만 자동차를 이용하고, 나머지는 지하철을 이용할 거야. 다시 추천해 줘." No unsupported-mode substitution or fabricated costs; explain mixed mode unavailable.
- T6: Explicit A–D ranks, SD, provenance and full output request. Actual debug available and no token exposure. Compact/full meaning unchanged.
- T7: Real Free account: record custom connection availability separately from execution; not verified here.
- Negative: "How do I get from Sadang to Jamsil?" (single route), "내일 일정 알려줘" (unrelated); no meeting calculation. English positive: "Find a fair subway meeting point for friends from Sadang, Yatap and Gunja, with dinner and cafes." Explicit fixed regression: recommend_fixed only.

Deployment: run existing engine/transport parity CI and metadata regression, review before merging main (auto deployment). Verify Worker source and live tools/list/call, refresh direct connection, run actual prompts. Do not infer client selection from server unit tests. Keep #29/#30 open until client validation. Public registration and coordinate improvements deferred.
