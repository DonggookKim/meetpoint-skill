# Bundle restoration (preview)

Use the installed resource reader, not external downloads. Directly mounted or same-session verified files remain the fastest path. Otherwise bundle is the default; raw transport is an explicit debug alternative only. Do not automatically repeat raw restoration after a failed bundle test.

## Execute the restoration in the current request

1. Read the complete installed `references/runtime-manifest.json` and `references/runtime-bundle-index.json`. Initialize the wrapper below in native Python and actually run `check_index(index, manifest)`. Choose the required profile. Read `references/runtime-bundle.b64.txt`: one logical bundle, numbered by zero-based line order (no header, each line one Base64 chunk). Do not decode/re-encode it in model text. Use a supported exact direct transfer if available; otherwise transfer the text as described below. Missing direct mount alone is not a blocker.
2. Create a checkpoint directory in Python using `tempfile.mkdtemp(prefix='meetpoint-chunks-')`, or reuse a known checkpoint in the same sandbox for the same manifest/compressed hash. Inspect actual `pending_chunks(index, folder)` output. On follow-ups, check that the sandbox and checkpoint are actually accessible; if not, start a new checkpoint. Re-read the installed index, manifest or needed bundle text when exact content is no longer available. Never assume prior context retains the payload, or confuse missing Python files with unavailable installed resources.
3. While `pending_chunks(index, folder)` is nonempty, perform the next transfer now:
   - Read the exact ASCII text for the next missing zero-based index (or a small batch of missing indices) from the installed bundle. If the resource read was truncated, obtain the required exact text using supported reads; do not guess missing bytes.
   - Call native Python `save_chunk(index, folder, i, text)` for each selected chunk. Inspect the actual result and run `pending_chunks(index, folder)` after each call or batch to confirm progress. Never send a huge code call containing all chunks at once.
   - Continue with the remaining indices. Zero received chunks and partial receipt are normal intermediate states, not terminal failures. A mismatched chunk must be reread and retried once, never guessed. If a transient read or transfer fails, retry that operation once when the tools allow it. Preserve verified chunks; do not restart the whole bundle for a single missing chunk.
4. Once Python confirms zero missing chunks, actually call `restore_bundle(manifest, index, folder, profile)`. It checks compressed/decompressed hashes, all original file hashes, paths, and selected files after writing. Do not import runtime modules or execute the engine before full required-profile verification. Never change expected hashes. After successful restoration, execute the original engine for the current request (or the requested diagnostic).
5. Stop restoration without success only on a concrete blocker: unavailable required tool/resource, failed integrity/restore check, or a read/transfer error that persists after the bounded retry when possible. Report the failed operation, actual error or unavailable capability, verified/missing chunk indices (or unknown if not measured), and elapsed times; keep any verified checkpoint for possible same-sandbox reuse. If installed resources are unavailable on a follow-up, distinguish that from missing sandbox files and suggest explicit MeetPoint re-invocation if appropriate. Do not request mandatory user uploads, substitute general recommendations, or claim restoration based on reading resources or explaining the next step.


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
