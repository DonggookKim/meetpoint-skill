---
name: meetpoint
description: Find and compare candidate meeting regions for multiple origins using straight-line distance, limited static transit data, or explicitly sourced native-web route evidence. Early prototype; no API keys or other plugins.
---

# MeetPoint

Use ChatGPT's available native web and code execution tools only. No user API keys, third-party plugins, user-side CLI, or direct HTTP requests from Python. If the runtime cannot access bundled scripts or data, state the blocker; never simulate execution.

## Workflow

1. Resolve each participant's origin to verified WGS84 coordinates (use native web search for ambiguous names/coordinates). Record mode: straight, transit, driving, walking. Never mix meters and seconds. Ask if an essential origin or mode is ambiguous.
2. Select a provider: geometry for all straight-line; static_transit only for the bundled six-station illustrative graph with exact station origins; web_evidence for real-route observations found using native web search. Static transit is not an authoritative timetable and must never be presented as a current trip estimate.
3. Execute the bundled `scripts/meetpoint.py` using Python 3 with a structured JSON input file or stdin. Resolve paths relative to this skill, not the working directory. See [input contract](references/input.md). Do not rewrite algorithms or read large data into the model.
4. For web evidence, generate candidate coordinates with prepare_only=true; keep the search bounded, retrieve actual published route information for matching origin/destination/mode and comparable time basis. Supply only observations with source URLs and explicit status. If missing, omit the row. Do not infer route times from proximity, search snippets without matching endpoints, or unrelated modes. No external plugin.
5. Display all A–D method groups (status, reason, candidate regions, representative coordinates, participant costs, mean, population SD, maximum, units). Show shared region IDs where present; do not fabricate four sets when a method lacks data. Distinguish discrete stations and sampled bounds from real polygons. State the search domain, coverage and approximate time basis, not a global optimum. Use a map if available. Venue search is deferred.

For the Phase 0 smoke test specifically, execute `scripts/smoke.py` and return its actual probe ID, asset SHA-256 and results; its separate method statuses refer to the historical packaging probe, not the Phase 1 engine.

## Limitations

Geometry runs A/B/C, not D. Static demo runs C/D, not arbitrary-coordinate A/B. Web evidence can run sampled A/C only where complete; no adaptive routing or graph access. All four algorithms exist but may be unavailable depending on provider. No live or door-to-door transit is guaranteed. Do not recommend actual venues. See [input contract](references/input.md).
