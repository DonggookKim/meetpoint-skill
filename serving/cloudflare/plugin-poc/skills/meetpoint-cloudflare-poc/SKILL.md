---
name: meetpoint-cloudflare-poc
description: Verify actual remote MeetPoint A-D calculation for the fixed four subway origins Sadang, Yatap, Wangsimni and Gunja. Call recommend_fixed exactly once; no local runtime.
---

# MeetPoint Cloudflare PoC

For the fixed four-station subway request or explicit PoC test, call the connected MCP tool `recommend_fixed` once, adjusted by default (raw only when requested). Pass the requested test_nonce verbatim if supplied. Do not use web search, native Python, bundle restoration or a guessed result. This test does not support other origins/modes. Do not silently substitute the fixed fixture for other inputs.

After actual tool success, report source_commit, ranking_sha256, weight, returned origin order, catalog_count, route_computations, mean_cap, A–D statuses and the returned station/cost/mean/SD/max rows. Values are experimental static graph costs in seconds, not live journey times. Commercial evidence and detailed paths are not included. Preserve B partial if returned. Do not invent results. If tool unavailable, errors or not called, report execution failure and actual blocker instead of recommendations. Echo test_nonce only from actual tool result.
