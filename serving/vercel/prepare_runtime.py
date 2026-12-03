"""Verify and stage the existing runtime before Vercel bundles the app."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / "skills" / "meetpoint"
DEST = HERE / "runtime"
ADAPTERS = ("probe.py", "split_probe.py", "recommend.py", "commercial_mcp.py", "mcp_probe.py", "debug_probe.py")

def main():
    commit = os.environ.get("VERCEL_GIT_COMMIT_SHA")
    if not commit:
        commit = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("missing valid source commit")
    manifest = (SOURCE / "references" / "runtime-manifest.json").read_bytes()
    bundle = {"runtime-manifest.json": manifest, "source-commit.txt": (commit + "\n").encode()}
    for name, expected in json.loads(manifest)["files"].items():
        path = Path(name)
        if len(path.parts) != 2 or path.parts[0] not in ("scripts", "assets") or ".." in path.parts:
            raise ValueError("unexpected runtime path")
        raw = (SOURCE / path).read_bytes()
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("runtime manifest mismatch: " + name)
        bundle[name] = raw
    for name in ADAPTERS:
        bundle[name] = (REPO / "serving" / "common" / name).read_bytes()
    if DEST.exists():
        shutil.rmtree(DEST)
    for name, raw in bundle.items():
        target = DEST / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    print("staged", len(bundle), "files from", commit)

if __name__ == "__main__":
    main()
