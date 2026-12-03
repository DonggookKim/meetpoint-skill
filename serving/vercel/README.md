# Vercel Hobby compute PoC (#34)

Private experimental deployment, no engine, ranking, Cloudflare, or plugin changes. CPython 3.13 / NetworkX 3.7 / Flask. No commercial signing or HTTP provider calls. The /mcp endpoint is fail-closed unless MEETPOINT_POC_TOKEN is a matching secret of at least 32 UTF-8 bytes. /ping only returns version and region metadata. Do not expose the PoC as the user-facing MCP server.

## Dashboard
Connect the existing repository to a Hobby project; deploy branch poc/34-vercel as a Preview, not main. Set Root Directory to serving/vercel and enable Include source files outside of Root Directory in the Build Step. Framework preset Flask; leave install/build/output overrides off (pyproject.toml defines the staging build). Enable automatically exposed system environment variables for VERCEL_GIT_COMMIT_SHA. Keep Fluid compute enabled, use Seoul (icn1), and enable Deployment Protection for All Deployments (or at least Preview). Add MEETPOINT_POC_TOKEN as a sensitive Preview environment variable (random 32+ bytes). Do not reuse production secrets. Redeploy after changes. Verify the build log reports staging with the actual commit, and /ping returns expected commit, Python version, and region. Vercel Git commit author must be associated with the Hobby owner; if automatic deploy is blocked, use an authorized Git deployment from the dashboard.

## Local test
From a clean checkout:
```sh
cd serving/vercel
uv run --python 3.13 python prepare_runtime.py
export MEETPOINT_POC_TOKEN="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
uv run --python 3.13 flask --app app run
```
Run benchmark.py from another terminal with the same token in its environment.
For the actual Preview, use its exact HTTPS .vercel.app URL. Keep Deployment Protection enabled; use a Vercel automation bypass secret only if supported by the project, otherwise an authenticated CLI/browser method or authorized local test. The bypass secret is optional and never printed. In a shell with the PoC token and, if needed, VERCEL_AUTOMATION_BYPASS_SECRET set securely:
```sh
python3 benchmark.py --base https://YOUR_PREVIEW.vercel.app --expected-commit YOUR_DEPLOYED_COMMIT --repeat 10
```
Never paste secrets into chat, commit them, or include them in exported logs. CPU header is Python thread CPU time within the authenticated handler through response serialization, not Vercel Active CPU billing telemetry; excludes module initialization and networking. Compare cold/warm response time separately and check Usage > Functions for Active CPU / provisioned memory / invocations. Stay within Hobby personal non-commercial terms and quotas. No public cutover or billing change.
