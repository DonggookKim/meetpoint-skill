# Runtime text restoration (standard Chat)

The installed Skill's files and the native Python sandbox may be separate. Use this fallback when the installed runtime files are not available to native code execution. This does not require Work, a URL download, a user-side CLI, MCP, or another Plugin.

## File acquisition

1. Read the installed Skill's `references/runtime-manifest.json` as a complete JSON object using the native installed-Skill resource reader. Never retrieve executable files from a web search or another plugin. Resolve paths relative to this installed Skill.
2. Choose the profile: `smoke` for the historical probe (2 files); `engine` for geometry/web_evidence without station catalog; `static_transit` for the legacy demo; `phase2` for Seoul station catalog/graph. Use actual file lists from the installed manifest, not hard-coded counts. The manifest lists exact relative paths and expected UTF-8 byte lengths and SHA-256 digests.
3. If an accessible package root already exists in the sandbox, read the listed files there and verify all bytes against the same manifest. Use only if verification succeeds. Otherwise read the exact complete installed resource text of each listed path; no summarization, regeneration, rewriting imports, reserialization of JSON, adding Markdown fences, newline normalization, or omitting the final newline. If a read returns a truncated file, obtain the complete file before proceeding. Use the actual text (not a guessed reproduction).
4. Pass the original texts to native Python as string values in a dictionary keyed by relative path. Keep the Python wrapper separate from the payload and use proper string escaping so that file bytes remain unchanged. Supply the original manifest as a parsed JSON object. Do not print all source texts to the user. If any required file is unavailable, stop.

## Verify and restore

Run the following small wrapper with the retrieved manifest and text dictionary. Do not run any restored script until the entire selected profile passes. This code is an explicit transport/integrity wrapper, not a replacement implementation of any search algorithm.

```python
from pathlib import Path, PurePosixPath
import hashlib
import tempfile

def restore_runtime(manifest, texts, profile):
    if manifest.get("schema_version") != 1 or profile not in (
        "smoke", "engine", "static_transit", "phase2"
    ):
        raise ValueError("unsupported runtime manifest/profile")
    paths = manifest["profiles"][profile]
    if not paths or len(paths) != len(set(paths)) or set(paths) != set(texts):
        raise ValueError("missing, duplicate or unexpected runtime files")
    verified = {}
    for path in paths:
        p = PurePosixPath(path)
        if (
            p.is_absolute() or len(p.parts) != 2 or p.as_posix() != path
            or p.parts[0] not in ("scripts", "assets")
            or any(part in (".", "..") for part in p.parts)
            or "\\" in path
            or (p.parts[0] == "scripts" and p.suffix != ".py")
            or (p.parts[0] == "assets" and p.suffix not in (".json", ".csv"))
        ):
            raise ValueError("invalid runtime path: " + path)
        raw = texts[path].encode("utf-8")
        expected = manifest["files"][path]
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("runtime integrity mismatch: " + path)
        verified[path] = raw
    root = Path(tempfile.mkdtemp(prefix="meetpoint-"))
    for path, raw in verified.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        if target.read_bytes() != raw:
            raise OSError("runtime write verification failed: " + path)
    return root
```

Call `root = restore_runtime(manifest, texts, profile)`. A mismatch requires re-reading the original resource; do not change expected hashes or patch source code to force success. If exact recovery fails, report it, do not execute unverified code. Hashes detect transmission errors relative to the installed manifest; they are not an independent publisher signature.

## Execute verified code

Use the native Python sandbox and standard library subprocess, not a remote host. For a smoke test, run `[sys.executable, str(root / "scripts/smoke.py")]`. For the Phase 1 or Phase 2 engine, run `[sys.executable, str(root / "scripts/meetpoint.py")]` with the structured request serialized as JSON on stdin. Use `subprocess.run(..., input=..., text=True, capture_output=True, timeout=60, cwd=root)` (no shell); inspect returncode, stderr and parsed stdout. Do not treat a failed process or a fabricated result as successful execution. Report runtime mode (direct_verified or restored_verified), selected profile, number of verified files and actual execution status separately from algorithm statuses. Include detailed errors on request. Reuse an existing root only in the same sandbox session after rechecking every required file against the currently installed manifest; no cross-conversation persistence is assumed.

For web_evidence, prepare the candidate points with prepare_only=true, gather source evidence using native web search, then run the same verified engine with evidence and prepare_only=false. Missing route evidence is still missing. This fallback does not create new routing data, implement dynamic graphs or enable direct external HTTP requests.

## Limits

If the native Python tool or installed resource reader is unavailable (e.g. on a particular model/surface), report the exact blocker and mark A–D not executed. No guessed algorithm outputs, no Work fallback, no mandatory attachment, no external plugin. Reading 8 source files costs model context and tool calls; measure full-engine transfer and repeat execution in normal web and mobile before considering a compact bundle.
