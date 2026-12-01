"""Build/check the installed runtime manifest; run only in development."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "meetpoint"
MANIFEST = ROOT / "references" / "runtime-manifest.json"

def build(root=ROOT):
    paths = sorted(
        p.relative_to(root).as_posix()
        for pattern in ("scripts/*.py", "assets/*.json", "assets/*.csv")
        for p in root.glob(pattern) if p.is_file()
    )
    files = {}
    for path in paths:
        raw = (root / path).read_bytes()
        raw.decode("utf-8")
        files[path] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    smoke = ["assets/sinbundang-demo.json", "scripts/smoke.py"]
    engine = [p for p in paths if p.startswith("scripts/")]
    if not set(smoke).issubset(paths) or "scripts/meetpoint.py" not in engine:
        raise ValueError("missing runtime entry point or smoke asset")
    return {"schema_version": 1, "files": files,
            "profiles": {"smoke": smoke, "engine": engine, "static_transit": engine + ["assets/sinbundang-demo.json", "assets/sinbundang-demo-coordinates.json"],
                         "phase2": engine + [p for p in paths if p.startswith("assets/seoul-")]}}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = json.dumps(build(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        if MANIFEST.read_text(encoding="utf-8") != content:
            raise SystemExit("runtime manifest stale; run tools/build_runtime_manifest.py")
    else:
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_bytes(content.encode("utf-8"))

if __name__ == "__main__":
    main()
