# Phase 0: Skills-only Plugin runtime acceptance

## Scope

Validate actual packaged Python and JSON resource access, not routing quality. No MCP, keys, network, external plugins, or end-user CLI. Native web-assisted data (provider A) and static data (provider B) are the approved initial design; the static fixture is the only implemented provider probe. Native web search availability and general evidence ingestion remain unverified. A–D search methods remain the phase 1 target; only a limited D graph demo is present. E is deferred (#1).

## Developer verification

From the repository root with Python 3:

```sh
python -m unittest discover -s tests -v
python skills/meetpoint/scripts/smoke.py
```

For packaging, create a ZIP with root plugin.json and the skills/ directory (exclude tests, git metadata, cache files). For example, from the repository root:

```sh
python -c "from pathlib import Path; from zipfile import ZipFile; paths=[Path('plugin.json'), *sorted(Path('skills').rglob('*'))]; z=ZipFile('meetpoint.zip','w'); [z.write(p,p.as_posix()) for p in paths if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc']; z.close()"
```

Use the supported plugin test/upload process for your account; see [package guide](https://developers.openai.com/plugins/build/plugins), [test guide](https://developers.openai.com/plugins/deploy/connect-chatgpt), and [submission guide](https://developers.openai.com/plugins/deploy/submission). Local desktop marketplaces are not proof of ordinary web/mobile availability. Do not submit for public review before acceptance.

## ChatGPT acceptance test (manual, pending)

Install/test the package using the supported ChatGPT plugin developer workflow. Disable unrelated plugins for this test. Start a fresh normal ChatGPT web conversation and invoke MeetPoint with:

> MeetPoint smoke test: 강남역과 정자역 예제에서 패키지에 포함된 Python과 JSON을 실제 실행하고 probe ID, asset SHA-256, 후보별 이동 시간 및 알고리즘 상태를 보여줘. 외부 API나 다른 Plugin은 사용하지 마.

Expected: probe meetpoint-phase0-v1; dataset sinbundang-six-station-demo-v1; asset SHA-256 2fc7e9da02c15ef0e650ba9076eddfa021f3e6e4764817653a4a382811d789cb; 6 stations evaluated. The top station is Cheonggyesan Entrance (480/540 seconds, mean 510, SD 30). Second is Yangjae Citizens' Forest (300/720), third Pangyo (840/180). A/B/C not implemented; D demo only.

The fixture is illustrative, not a current timetable. Inspect actual execution evidence; matching expected text alone is not a pass. Record account surface, date, install method, observed script/asset access, output, and errors. Repeat on mobile and desktop when available. If code execution or bundled files are unavailable, mark failed rather than manually recreating the result.

Next: separately test native web lookup of public station coordinates and timetables; then implement evidence ingestion and general static datasets with license review. Confirm that native web and code tools can be used from the installed plugin before A–D implementation.

## Current status

Five local Python unit tests passed in a sandbox. ChatGPT installation, normal web/mobile execution, manifest acceptance by the platform, and public review have not been tested.
