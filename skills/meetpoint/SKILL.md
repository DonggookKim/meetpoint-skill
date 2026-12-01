---
name: meetpoint
description: Find and compare candidate meeting regions for multiple origins using straight-line distance, limited static transit data, or explicitly sourced native-web route evidence. Early prototype; no API keys or other plugins.
---

# MeetPoint

Use ChatGPT's available native web and code execution tools only. No user API keys, third-party plugins, user-side CLI, or direct HTTP requests from Python. If the installed files are not directly accessible to native Python, use [verified bundle restoration](references/runtime-bundle-restore.md) by default; [raw text restoration](references/runtime-restore.md) is an explicit debug alternative. If required tools, exact resources, or integrity verification are unavailable, report the blocker; never simulate execution.

## Workflow

1. Resolve each participant's origin to verified WGS84 coordinates (use native web search for ambiguous names/coordinates). Record mode: straight, transit, driving, walking. Never mix meters and seconds. Ask if an essential origin or mode is ambiguous.
2. Select a provider: geometry for all straight-line; static_transit only for the bundled six-station illustrative graph with exact station origins; web_evidence for real-route observations found using native web search. Static transit is not an authoritative timetable and must never be presented as a current trip estimate.
3. Run the original `scripts/meetpoint.py` in native Python with structured JSON input. Read [runtime restoration](references/runtime-restore.md) and [runtime manifest](references/runtime-manifest.json). Select the engine profile (geometry/web_evidence) or static_transit profile. Verify directly accessible files or restore the verified compressed bundle to a fresh sandbox directory and verify every required file against the manifest before executing. Do not rewrite algorithms. Report runtime mode, verified file count and actual execution status. See [input contract](references/input.md).
4. For web evidence, generate candidate coordinates with prepare_only=true; keep the search bounded, retrieve actual published route information for matching origin/destination/mode and comparable time basis. Supply only observations with source URLs and explicit status. If missing, omit the row. Do not infer route times from proximity, search snippets without matching endpoints, or unrelated modes. No external plugin.
5. Display all A–D method groups (status, reason, candidate regions, representative coordinates, participant costs, mean, population SD, maximum, units). Show shared region IDs where present; do not fabricate four sets when a method lacks data. Distinguish discrete stations and sampled bounds from real polygons. State the search domain, coverage and approximate time basis, not a global optimum. Use a map if available. Venue search is deferred.

For the Phase 0 smoke test specifically, use the smoke profile with the same integrity-checked restoration workflow, execute `scripts/smoke.py` and return its actual probe ID, asset SHA-256 and results; its separate method statuses refer to the historical packaging probe, not the Phase 1 engine.

## Limitations

Geometry runs A/B/C, not D. Static demo runs C/D, not arbitrary-coordinate A/B. Web evidence can run sampled A/C only where complete; no adaptive routing or graph access. All four algorithms exist but may be unavailable depending on provider. No live or door-to-door transit is guaranteed. Do not recommend actual venues. See [input contract](references/input.md).

## Phase 2 Preview runtime test

For explicit Phase 2 tests, select the `phase2` profile. Use the bundle restoration guide, check all chunks and files before importing `contracts.py` and `station_providers.py`, then call the original `StaticTransitGraphProvider().load()`. NetworkX is required; report import failure rather than installing dependencies. Report actual graph counts only after execution. The legacy normal A–D workflow is not integrated with this new graph yet. Retain raw files for debug comparison in this preview.
