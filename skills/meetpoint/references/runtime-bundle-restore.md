# Bundle restoration (preview)

Use the installed resource reader, not external downloads. Directly mounted or same-session verified files remain the fastest path. Otherwise bundle is the default; raw transport is an explicit debug alternative only. Do not automatically repeat raw restoration after a failed bundle test.

1. Read `references/runtime-manifest.json` and `references/runtime-bundle-index.json`. Run `check_index(index, manifest)` in native Python. Choose a profile. Read `references/runtime-bundle.b64.txt`: one logical bundle, numbered by zero-based line order (no header, each line one Base64 chunk). Do not decode/re-encode it in model text. If the reader supports a file attachment or direct transfer, use that; do not assume it does.
2. In Python create a checkpoint directory using `tempfile.mkdtemp(prefix='meetpoint-chunks-')`. For same-session reuse retain its path and use `pending_chunks(index, folder)`. Send only missing chunks as exact ASCII strings to `save_chunk(index, folder, i, text)` in separate small calls or batches; verify each immediately. Never send a huge code call containing all chunks at once. A mismatched chunk must be reread, not guessed. The index identifies the current bundle via its manifest/compressed hash; on a new installed version use a new checkpoint. No cross-conversation persistence assumption.
3. After zero missing chunks call `restore_bundle(manifest, index, folder, profile)`. It checks compressed/decompressed hashes, all original file hashes, paths, and selected files after writing. Until then do not import runtime modules or execute the engine. Never change expected hashes. On incomplete transfer stop and report verified chunk indices, actual error, and elapsed times. Reuse verified checkpoints in the same sandbox.

```python
from pathlib import Path, PurePosixPath
import base64
import hashlib
import json
import lzma
import tempfile

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def check_index(index, manifest):
    if index["schema_version"] != 1 or index["codec"] != "xz+base64":
        raise ValueError("unsupported bundle format")
    if index["files"] != sorted(manifest["files"]):
        raise ValueError("bundle/manifest file set mismatch")
    if not 0 < index["json_bytes"] <= 2_000_000:
        raise ValueError("invalid bundle output size")
    if not 0 < index["compressed_bytes"] <= 2_000_000:
        raise ValueError("invalid compressed size")
    if not 0 < len(index["chunks"]) <= 1024:
        raise ValueError("invalid chunk count")
    if digest(json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")) != index["manifest_sha256"]:
        raise ValueError("bundle manifest mismatch")

def save_chunk(index, folder, i, text):
    if type(i) is not int or not 0 <= i < len(index["chunks"]):
        raise ValueError("invalid chunk index")
    raw = text.encode("ascii")
    expected = index["chunks"][i]
    if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
        raise ValueError("bundle chunk mismatch: " + str(i))
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("%04d.txt" % i)).write_bytes(raw)

def pending_chunks(index, folder):
    missing = []
    for i, expected in enumerate(index["chunks"]):
        path = Path(folder) / ("%04d.txt" % i)
        if not path.is_file():
            missing.append(i)
            continue
        raw = path.read_bytes()
        if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
            missing.append(i)
    return missing

def restore_bundle(manifest, index, folder, profile):
    check_index(index, manifest)
    if manifest["schema_version"] != 1 or profile not in manifest["profiles"]:
        raise ValueError("unsupported runtime profile")
    missing = pending_chunks(index, folder)
    if missing:
        raise ValueError("missing or corrupt bundle chunks: " + str(missing))
    encoded = b"".join((Path(folder) / ("%04d.txt" % i)).read_bytes()
                       for i in range(len(index["chunks"])))
    compressed = base64.b64decode(encoded, validate=True)
    if len(compressed) != index["compressed_bytes"] or digest(compressed) != index["compressed_sha256"]:
        raise ValueError("compressed bundle integrity mismatch")
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=128*1024*1024)
    raw = decoder.decompress(compressed, max_length=index["json_bytes"]+1)
    if (len(raw) != index["json_bytes"] or not decoder.eof or decoder.unused_data
            or digest(raw) != index["json_sha256"]):
        raise ValueError("decompressed bundle integrity mismatch")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate bundle path: " + key)
            result[key] = value
        return result
    texts = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(texts, dict) or set(texts) != set(manifest["files"]):
        raise ValueError("bundle runtime file set mismatch")
    verified = {}
    for path, text in texts.items():
        p = PurePosixPath(path)
        if (p.is_absolute() or len(p.parts) != 2 or p.as_posix() != path
                or "\\" in path or any(x in (".", "..") for x in p.parts)
                or p.parts[0] not in ("scripts", "assets")
                or (p.parts[0] == "scripts" and p.suffix != ".py")
                or (p.parts[0] == "assets" and p.suffix not in (".json", ".csv"))):
            raise ValueError("invalid bundle path: " + path)
        content = text.encode("utf-8")
        expected = manifest["files"][path]
        if len(content) != expected["bytes"] or digest(content) != expected["sha256"]:
            raise ValueError("runtime integrity mismatch: " + path)
        verified[path] = content
    paths = manifest["profiles"][profile]
    if not paths or len(paths) != len(set(paths)) or not set(paths) <= set(verified):
        raise ValueError("invalid selected profile")
    root = Path(tempfile.mkdtemp(prefix="meetpoint-bundle-"))
    for path in paths:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(verified[path])
        if target.read_bytes() != verified[path]:
            raise OSError("runtime write verification failed: " + path)
    return root
```

Report mode `bundle_restored_verified` only after full verification; `direct_verified` for verified existing files, `raw_restored_verified` for explicit raw debug. Report chunk count, transferred Base64 bytes, reuse, read/transfer/writes/verification/decompression/engine timing separately, and total wall time including tool gaps. Resource retrieval is not proof of Python restoration. Phase 2 preview test: after verifying `phase2`, import NetworkX and the original station providers, call StaticTransitGraphProvider().load(); actual graph counts only after execution. The original meetpoint.py supports Phase 2 target_catalog and subway_etl_graph requests as well as legacy input. Use the actual verified phase2 profile and input contract. No Work, remote computer, external Plugin/API or substitute algorithm.
