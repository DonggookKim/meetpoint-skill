"""Build the OpenAI review ZIP without modifying the private PoC package."""
import argparse
import json
import re
import struct
import zlib
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
POC = HERE.parent / "plugin-poc"
URL_OPTIONS = {
    "website": "websiteURL",
    "support": "supportURL",
    "privacy": "privacyPolicyURL",
    "terms": "termsOfServiceURL",
}
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
SEMVER = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"


def https_url(value):
    if not value or len(value) > 1024 or any(
        c.isspace() or ord(c) < 32 or c == "\\" for c in value
    ):
        raise ValueError("Enter a complete public HTTPS URL.")
    parsed = urlsplit(value)
    host = (parsed.hostname or "").rstrip(".")
    if (
        parsed.scheme != "https" or not host or "." not in host
        or parsed.username is not None or parsed.password is not None
        or host in {"example.com", "example.net", "example.org"}
        or host.endswith((".example", ".invalid", ".test", ".local", ".localhost",
                          ".example.com", ".example.net", ".example.org"))
    ):
        raise ValueError("Use a public HTTPS URL, not a placeholder or credentials.")
    return value


def checked_icon(path):
    if path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("Icon must not exceed 5 MiB.")
    data = path.read_bytes()
    if not data.startswith(PNG_MAGIC) or len(data) < 45:
        raise ValueError("Icon must be a valid PNG.")
    pos = len(PNG_MAGIC)
    chunk_types = []
    while pos + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + size
        if end + 4 > len(data):
            break
        expected_crc, = struct.unpack_from(">I", data, end)
        if expected_crc != zlib.crc32(data[pos + 4:end]):
            raise ValueError("Icon PNG has a corrupt chunk.")
        if not chunk_types:
            if kind != b"IHDR" or size != 13:
                raise ValueError("Icon must be a valid PNG.")
            width, height = struct.unpack_from(">II", data, pos + 8)
            if width != height or not 256 <= width <= 4096:
                raise ValueError("Icon must be square and 256–4096 px.")
        chunk_types.append(kind)
        pos = end + 4
        if kind == b"IEND" and size == 0 and pos == len(data) and b"IDAT" in chunk_types:
            return data
    raise ValueError("Icon PNG is incomplete or invalid.")


def build(args):
    manifest = json.loads((HERE / "plugin.template.json").read_text(encoding="utf-8"))
    if not re.fullmatch(SEMVER, args.version):
        raise ValueError("Version must be a stable semantic version (MAJOR.MINOR.PATCH).")
    manifest["version"] = args.version
    meta = manifest["extensions"]["com.openai"]
    interface = meta["interface"]
    publisher = args.publisher.strip()
    if not publisher or len(publisher) > 80 or any(ord(c) < 32 for c in publisher):
        raise ValueError("Supply the verified publisher name (1–80 characters).")
    manifest["author"] = {"name": publisher}
    interface["developerName"] = publisher
    for option, field in URL_OPTIONS.items():
        interface[field] = https_url(getattr(args, option))
    meta["review"]["demo_recording_url"] = https_url(args.demo)
    if not all(re.fullmatch(r"[A-Z]{2}", code) for code in args.country):
        raise ValueError("Use two-letter uppercase country codes.")
    if args.country:
        meta["publication"]["countries"] = sorted(set(args.country))
    icon = checked_icon(args.icon)
    interface["logo"] = interface["composerIcon"] = "./assets/icon.png"
    cases = meta["review"]["test_cases"]
    if len(cases["positive"]) != 5 or len(cases["negative"]) != 3:
        raise ValueError("Initial review requires exactly five positive and three negative cases.")

    mcp = json.loads((POC / "mcp.json").read_text(encoding="utf-8"))
    servers = mcp["mcpServers"]
    if set(servers) != {"meetpoint-vercel"}:
        raise ValueError("Expected exactly one MeetPoint MCP server.")
    server = servers["meetpoint-vercel"]
    if set(server) != {"type", "url"} or server["type"] != "streamable-http":
        raise ValueError("The public profile expects the verified no-auth HTTP configuration.")
    https_url(server["url"])

    # Explicit allowlist: do not include git files, private tool bindings, tokens,
    # test credentials, developer notes, or unrelated files from the PoC directory.
    with ZipFile(args.output, "x", compression=ZIP_DEFLATED) as package:
        package.writestr("plugin.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        package.writestr("mcp.json", json.dumps(mcp, ensure_ascii=False, indent=2) + "\n")
        package.writestr("assets/icon.png", icon)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in URL_OPTIONS:
        parser.add_argument(f"--{option}", required=True)
    for option in ("publisher", "version", "demo"):
        parser.add_argument(f"--{option}", required=True)
    parser.add_argument("--icon", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--country", action="append", default=[], help="Optional, repeatable")
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(f"Wrote {args.output}. Public URL access and portal checks still require verification.")


if __name__ == "__main__":
    main()
