"""Stage the verified engine runtime for the Worker; never change engine files."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / "skills" / "meetpoint"
DEST = HERE / "src"

def main():
    manifest_path = SOURCE / "references" / "runtime-manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    paths = manifest["files"]
    # Verify every source before modifying the staging directory.
    for name, expected in paths.items():
        path = Path(name)
        if len(path.parts) != 2 or path.parts[0] not in ("scripts", "assets") or ".." in path.parts:
            raise ValueError("unexpected runtime path: " + name)
        raw = (SOURCE / path).read_bytes()
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("runtime manifest mismatch: " + name)
    for directory in ("scripts", "assets"):
        target = DEST / directory
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
    for name in paths:
        shutil.copyfile(SOURCE / name, DEST / name)
    shutil.copyfile(manifest_path, DEST / "runtime-manifest.json")
    # Platform-independent protocol/probes are staged alongside the verified engine.
    for name in ("probe.py", "split_probe.py", "recommend.py", "commercial_mcp.py", "mcp_probe.py", "debug_probe.py"):
        shutil.copyfile(HERE.parent / "common" / name, DEST / name)
    commit = subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip()
    (DEST / "source-commit.txt").write_text(commit + "\n", encoding="utf-8")
    print(f"staged {len(paths)} verified runtime files from {commit}")

if __name__ == "__main__":
    main()
