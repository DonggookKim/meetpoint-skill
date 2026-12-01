"""Build a deterministic transport bundle from verified runtime files; development only."""
import argparse
import base64
import gzip
import hashlib
import json
import lzma
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "skills" / "meetpoint"
CHUNK_CHARS = 4096


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def build(root=ROOT):
    manifest = json.loads((root / "references/runtime-manifest.json").read_text(encoding="utf-8"))
    texts = {}
    for path, expected in sorted(manifest["files"].items()):
        raw = (root / path).read_bytes()
        if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
            raise ValueError("source integrity mismatch: " + path)
        texts[path] = raw.decode("utf-8")
    payload = canonical(texts)
    compressed = lzma.compress(payload, format=lzma.FORMAT_XZ, preset=6)
    encoded = base64.b64encode(compressed).decode("ascii")
    chunks = [encoded[i:i+CHUNK_CHARS] for i in range(0, len(encoded), CHUNK_CHARS)]
    index = {
        "schema_version": 1, "codec": "xz+base64",
        "manifest_sha256": digest(canonical(manifest)),
        "files": sorted(texts), "json_bytes": len(payload), "json_sha256": digest(payload),
        "compressed_bytes": len(compressed), "compressed_sha256": digest(compressed),
        "base64_bytes": len(encoded), "chunk_chars": CHUNK_CHARS,
        "chunks": [{"bytes": len(c), "sha256": digest(c.encode("ascii"))} for c in chunks],
    }
    return index, chunks


def write_bundle(root, output):
    index, chunks = build(root)
    output.mkdir(parents=True, exist_ok=True)
    (output / "runtime-bundle-index.json").write_bytes((json.dumps(index, indent=2)+"\n").encode("utf-8"))
    (output / "runtime-bundle.b64.txt").write_bytes(("\n".join(chunks)+"\n").encode("ascii"))
    return index


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(write_bundle(args.root, args.output_dir), indent=2))
