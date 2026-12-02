---
name: meetpoint-cloudflare-poc
description: Find fair and efficient meeting places for multiple Seoul-area subway origins (약속 장소, 중간 지점, 모임 장소, 식사·카페). Use actual remote recommend and commercial evidence; fixed regression only on explicit request.
---

# MeetPoint Cloudflare MCP

This package adds guidance to the remote MCP connection, not a local engine. Use `recommend` for ordinary multi-origin requests, even Sadang/Yatap/Wangsimni/Gunja. Use `recommend_fixed` only for an explicitly requested fixed regression test.

Preserve all origin identities and modes. Support 2–30 explicit Seoul-area subway stations, all transit; ask about ambiguity, explain unsupported inputs, never substitute. Call recommend for every supported changed origin/mode/travel configuration. If tool access is missing, ask the user to select the app again; if execution fails, explain the actual failure without a generic recommendation or local fallback.

Use compact by default. Resolve method ordered target IDs against the region table; preserve participant order and original ranks. For requested amenities, use native web search for the returned plan and attach_commercial with actual source evidence and exact signed token if available. Match source/dataset/request/ranking identities and join by region_id. Do not invent POIs or coordinates, combine commercial and travel ranking, or reuse a prior context after changed input. If commercial is unavailable, explain that only travel was evaluated.

Default answer: in the user's language, compare distinct candidates for fairness, average and longest trip using actual participant minutes; explain eligible mean cap and partial coverage where relevant. C is fairness-ranked within a maximum threshold, not necessarily minimum maximum. Static graph costs exclude initial waiting, station access and egress; not live trip times. Cite actual commercial sources and distinguish confirmed, incomplete and unknown evidence; straight-line radius is not walking distance. No technical identifiers, A–D labels, SD or logs unless explicitly requested. Never display the context token.

Explicit debug: report actual A–D statuses/coverage, costs, SD, provenance and requested diagnostics. Full is only for explicit detailed output; it runs a new calculation and may exceed client limits. Fixed regression: call recommend_fixed once, adjusted unless raw requested, pass nonce if supplied; report only actual verification values. No web or commercial for fixed regression.
