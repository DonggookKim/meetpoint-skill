"""Stage a minimal deployable Cloud Run source directory from a committed revision."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

REPO = Path(__file__).resolve().parents[2]
ADAPTER = ("probe.py", "split_probe.py", "recommend.py", "commercial_mcp.py", "mcp_probe.py")

def stage(dest, ref):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(REPO), *args])
    commit = git("rev-parse", "--verify", ref + "^{commit}").decode().strip()
    def read(path):
        return git("show", commit + ":" + path)
    manifest = read("skills/meetpoint/references/runtime-manifest.json")
    bundle = {"runtime-manifest.json": manifest, "source-commit.txt": (commit + "\n").encode()}
    for name, expected in json.loads(manifest)["files"].items():
        path = Path(name)
        if len(path.parts) != 2 or path.parts[0] not in ("scripts", "assets") or ".." in path.parts:
            raise ValueError("unexpected runtime path")
        raw = read("skills/meetpoint/" + name)
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("runtime manifest mismatch: " + name)
        bundle[name] = raw
    for name in ADAPTER:
        bundle[name] = read("serving/cloudflare/src/" + name)
    for name in ("app.py", "Dockerfile", "requirements.txt", "benchmark.py"):
        bundle[name] = read("serving/cloudrun/" + name)
    dest.mkdir(parents=True, exist_ok=False)
    for name, raw in bundle.items():
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    print("staged", commit, "to", dest)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--ref", default="HEAD")
    args = p.parse_args()
    stage(args.output, args.ref)
