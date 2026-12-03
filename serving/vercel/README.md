# MeetPoint — Vercel primary serving (#34)

Vercel Hobby is the first development/serving target as of 2026-12-03. No billing card or plan upgrade, rate limiting/quota guard deferred. Existing Cloudflare deployment is retained as secondary, not a gateway. Both stage the same original engine and platform-independent code under serving/common. No ranking/engine changes. Personal non-commercial Hobby terms apply.

## Deployment
- Git main, Root Directory serving/vercel, Flask, Include source files outside Root Directory ON, automatically expose system environment variables ON; default commands from pyproject.toml.
- Fluid Compute on, icn1, 30 seconds max duration. Production URL https://meetpoint-skill-gytg.vercel.app/mcp. Confirm /ping source_commit after deployment.
- Production/Preview (as appropriate): MEETPOINT_POC_ALLOW_ANONYMOUS=true explicitly for ChatGPT No authentication; default remains closed unless valid MEETPOINT_POC_TOKEN (32+ bytes). The public endpoint consumes quota. No new quota controls this PR.
- Set MEETPOINT_COMMERCIAL_SIGNING_KEY to a newly generated secret (32+ UTF-8 bytes), in Production and separately Preview if needed. Generate with openssl rand -hex 32; never expose/commit it. Redeploy. Without it only recommend and recommend_fixed are advertised; with it attach_commercial and signed context are enabled. A signed context binds identity/rank, not search provenance (#32). Never change ranks or fabricate evidence. Native web only as before; no new provider.
- Preview-only diagnostics: MEETPOINT_DEBUG=true, MEETPOINT_DEBUG_TOKEN random 32+ bytes, VERCEL_ENV=preview supplied by Vercel. Never enable debug in production. Deployment Protection can additionally require bypass; keep Preview protected. /debug/* and legacy /environment, /assets, /graph, /routes, /recommend, /split/* require the debug Bearer token and Preview. /ping is public version metadata. The common debug fixture is synthetic, not real business evidence. Transport is bounded to commit-pinned fixture URL, no redirects.
- ChatGPT: create/edit custom MCP with URL above, No authentication; refresh tools after deployment. Select app explicitly for High/Instant. Separate Free testing and automatic discovery (#29).

## Local tests
```sh
cd serving/vercel
uv run --python 3.13 python prepare_runtime.py
uv run --python 3.13 python -m unittest -v test_auth test_serving
```
Cloudflare parity suites stage the same common source; retain legacy Cloudflare debug client and rollback deployment.

## Real benchmark
Use an exact trusted Vercel URL and commit. Anonymous mode explicitly omits bearer credentials:
```sh
python3 benchmark.py --base https://meetpoint-skill-gytg.vercel.app --expected-commit DEPLOYED_SHA --repeat 10 --anonymous
```
For private endpoint omit --anonymous and securely set MEETPOINT_POC_TOKEN. For authenticated Preview use VERCEL_AUTOMATION_BYPASS_SECRET only if needed. See debug_benchmark.py for full stage benchmark. Do not paste credentials or signed context.
Logs: meetpoint_vercel_poc includes method, tool, HTTP status, safe reason, engine status, engine request ID/ranking hash where available, handler thread CPU and wall. Excludes startup, networking, and background threads; not Vercel Active CPU billing. Usage dashboard tracks actual billing meters. Initial actual 2 recommend calls: 72.997 and 92.011ms handler CPU; Cloudflare invocation CPU 427ms single baseline, different measurement boundaries. Cold/warm and larger-origin tests remain separate.
