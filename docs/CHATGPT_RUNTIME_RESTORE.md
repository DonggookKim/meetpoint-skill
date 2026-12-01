# Text-based runtime restoration experiment

## Personal ChatGPT test (user-reported)

The installed MeetPoint Skill was invoked in standard Chat, without Work, other Plugins, external APIs or MCP. A three-origin transit request (Hongik University, Gangnam, Jeongja) reported that installed sources were readable but not directly mounted into the Python sandbox. No A–D engine execution occurred; the recommendation was a web-only fallback.

A subsequent user-directed Phase 0 probe reported successful native Python execution (Python 3.13.5), complete installed resource reads, exact UTF-8 text restoration of smoke.py (2691 bytes) and sinbundang-demo.json (612 bytes) in their original relative directories, and successful execution (exit 0, JSON stdout, empty stderr). Asset SHA-256 2fc7e9da02c15ef0e650ba9076eddfa021f3e6e4764817653a4a382811d789cb matches the original asset in the uploaded main ZIP. All ten runtime files in that ZIP matched the Git blob IDs in main bfdf01e351fcbdd8ebe9d6531bdc327a4544a723. The user report did not provide an independent restored smoke.py hash; do not overstate its byte identity. These are user-reported installed-chat results, not a new direct inspection of that chat's filesystem.

## Decision

Implement approach A: installed resource read -> native Python text restoration -> per-file hash/byte-count verification -> original code execution. Preserve existing modules and data unchanged. No MCP, server, credentials, external plugin, user-side CLI, remote downloads or mandatory uploads. Bundle compression (approach B) is deferred. The manifest is generated in development; regenerate it after any runtime source/data change and CI rejects stale manifests.

## Retest after reinstall/update

In a new ordinary ChatGPT web chat, then on mobile:
1. Ask for the smoke test, requiring actual runtime mode, verified file count, exit status and asset hash (2 files).
2. Ask for straight-line A–D for Hongik University, Gangnam, Jeongja (8 verified scripts, A/B/C expected executable, D unsupported). Check actual script execution and correct coordinates.
3. Ask for the bundled illustrative static transit fixture for Gangnam and Jeongja (10 files, C/D executable, A/B unsupported). Check best D station and 480/540 seconds.
4. Ask for the three-origin public-transit request with actual web evidence (8 files). Expect A/C only when complete evidence exists for sampled points; B/D unsupported. No unsupported graph or invented route data.
5. Record native Python availability, installed resource readability, exact restoration, hash verification, execution status, route coverage and tool/token costs. Do not infer platform-wide support from a single test.

The local CI tests emulate text transport; successful CI does not establish installed plugin behavior. Large asset transport, mobile, and production transit/road/walking data remain unverified. Static fixture still illustrative only.
