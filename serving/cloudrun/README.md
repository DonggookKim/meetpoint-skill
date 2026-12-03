# Cloud Run compute PoC (#34)

Compare the unchanged MeetPoint engine under native CPython against the Cloudflare Preview measurement (427 ms CPU, 4 origins, 659 targets). No Production endpoint or plugin change. No public access, commercial API calls, debug secret, or new provider in this PoC. Original MCP dispatch and engine are reused from the same committed revision. Cloud Run identity-token authentication is intentionally required; do not make the service public for this initial test.

## Local
From a committed checkout (Python 3.13; NetworkX 3.7):
```sh
python serving/cloudrun/package.py --output /tmp/meetpoint-cloudrun-poc
cd /tmp/meetpoint-cloudrun-poc
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```
In another terminal, from the staged directory (use commit from source-commit.txt):
```sh
python benchmark.py --base http://127.0.0.1:8080 --expected-commit "$(cat source-commit.txt)" --repeat 5
```

## Private Cloud Run deployment
Prerequisites: an authorized GCP project with billing enabled, Cloud Run, Cloud Build and Artifact Registry APIs, a suitably authorized build service account and operator IAM. Set a budget alert before deployment (not a hard spending cap); free tier is shared and Seoul is Tier 2. Source build and image storage, logging and network can incur separate charges. No changes to account/project without operator authorization. Use an empty staging directory outside repository; do not include local credentials or the local .venv in a deployment source. Stage separately if already tested locally.
```sh
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
python serving/cloudrun/package.py --output /tmp/meetpoint-cloudrun-deploy
gcloud run deploy meetpoint-cpu-poc --source /tmp/meetpoint-cloudrun-deploy \
  --region asia-northeast3 --cpu 1 --memory 512Mi --concurrency 1 \
  --min-instances 0 --max-instances 1 --timeout 60s --no-allow-unauthenticated \
  --cpu-throttling --no-cpu-boost
```
Use the returned service URL. From the staged directory:
```sh
export CLOUD_RUN_ID_TOKEN="$(gcloud auth print-identity-token)"
python benchmark.py --base https://YOUR_SERVICE.run.app --expected-commit "$(cat source-commit.txt)" --repeat 5
unset CLOUD_RUN_ID_TOKEN
```
The service account identity used for invoking needs roles/run.invoker. Do not paste identity tokens into chat or logs. CPU header is process CPU elapsed through response serialization on a single synchronous worker; not Cloud Run billed CPU and not inclusive of startup. Measure cold start separately, review Cloud Run request latency, instance startup and billable instance time metrics; compare ranking hash and measured CPU, not cross-platform CPU as exact equivalents. For initial parity keep commercial signing disabled (Cloudflare Preview baseline was unsigned). Remove PoC service and its dedicated artifacts when finished; verify no unrelated resources are deleted. No auto-deploy or production migration. 
