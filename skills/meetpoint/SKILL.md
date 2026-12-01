---
name: meetpoint
description: Run the MeetPoint offline package smoke test for Gangnam and Jeongja stations, or explain current limitations when asked for fair meeting regions. Phase 0 prototype only.
---

# MeetPoint (Phase 0)

This skill validates bundled file access and deterministic Python execution in ChatGPT. It requires no other plugin, credentials, network calls, or user-side installation of software.

When asked to run the MeetPoint smoke test, execute the bundled `scripts/smoke.py` with Python 3 using the available code execution environment. Resolve the script relative to this skill's directory, not the working directory. The script reads `assets/sinbundang-demo.json` itself and returns compact JSON. Do not rewrite the script, paste fixture contents into the model, or fabricate output if execution is unavailable. If either file is unavailable, report the blocker and mark the probe failed.

Report the probe identifier, asset SHA-256, station candidates, per-origin durations, mean, population standard deviation, maximum, and method statuses from the actual output. Convert seconds to minutes only for presentation. Explain that this is a six-station illustrative fixture, not a live timetable or a recommendation for an actual trip. A/B/C are not implemented; D is a graph demo. No actual venue or global-optimum claims.

For other requests, explain this prototype's scope. If the user asks for a real recommendation, use native web search only when available and explicitly distinguish sourced facts from estimates; do not claim the probe computed those routes. General web-assisted ingestion, production static datasets, region extraction and multimodal routing are future work. Never require an API key or another plugin.
