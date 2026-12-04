# This adapter is concatenated with selected canonical definitions at build time.
# It is not a separate executable or shipped as a separate file.

class EmbeddedFile:
    def __init__(self, name):
        self.name = name

    def read_bytes(self):
        raw = EMBEDDED_DATA[self.name].encode("utf-8")
        expected = ASSET_MANIFEST["assets/" + self.name]
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("embedded asset integrity mismatch: " + self.name)
        return raw

    def read_text(self, encoding="utf-8"):
        return self.read_bytes().decode(encoding)


class EmbeddedAssets:
    def __truediv__(self, name):
        return EmbeddedFile(name)


def agensi_run(request):
    if not isinstance(request, dict) or set(request) - {"origins", "graph_weight"}:
        raise ProviderError("invalid_input", "Only origins and graph_weight are supported")
    weight = request.get("graph_weight", "adjusted")
    if weight not in ("raw", "adjusted"):
        raise ProviderError("invalid_input", "Unknown graph weight")
    rows = request.get("origins")
    if not isinstance(rows, list) or not 2 <= len(rows) <= MAX_PARTICIPANTS:
        raise ProviderError("invalid_input", "Expected 2–30 participants")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {"id", "station", "station_target_id", "mode"}:
            raise ProviderError("invalid_input", "Invalid origin fields")
        if row.get("mode") != "transit":
            raise ProviderError("graph_origin_unsupported", "Only subway station transit is supported")
        for key, limit in (("id", 64), ("station", 128), ("station_target_id", 128)):
            if key in row and (not isinstance(row[key], str) or not row[key].strip()
                               or len(row[key]) > limit):
                raise ProviderError("invalid_input", "Invalid " + key)
        pid = row.get("id")
        if not pid or pid in ids or not (row.get("station") or row.get("station_target_id")):
            raise ProviderError("invalid_input", "Unique IDs and explicit station identity required")
        ids.add(pid)
    try:
        _nx()
    except ValueError as exc:
        raise ProviderError("dependency_unavailable", str(exc)) from exc
    graph = StaticTransitGraphProvider().load()
    origins, resolved = _resolve(request, graph)
    provider = GraphDistanceProvider(graph, resolved, weight)
    output = run_target_search(origins, graph.catalog, provider)
    methods = []
    for method in output["methods"]:
        entries = []
        for row in method["regions"]:
            ev = row["representative"]
            entries.append({"target_id": row["target_id"], "target_name": row["target_name"],
                            "costs": [c["value"] for c in ev["costs"]],
                            "mean": ev["mean"], "sd": ev["sd"], "maximum": ev["maximum"]})
        methods.append({**{k: v for k, v in method.items()
                           if k not in ("regions", "reachable_target_ids", "search_seconds")},
                        "regions": entries})
    return {"status": "ok", "source_commit": SOURCE_COMMIT,
            "dataset": {"id": graph.metadata["dataset_id"],
                        "upstream_commit": graph.metadata["upstream_commit"],
                        "sha256": hashlib.sha256(canonical(ASSET_MANIFEST)).hexdigest()},
            "ranking_sha256": hashlib.sha256(canonical(ranking_projection(output))).hexdigest(),
            "graph_weight": weight, "unit": output["unit"], "time_basis": output["time_basis"],
            "origins": [{"id": item.origin.point.id, "station": item.origin.point.station,
                         "station_target_id": item.station_target_id} for item in resolved],
            "reference": output["reference"], "catalog_count": output["catalog_count"],
            "route_computations": output["route_computations"], "methods": methods,
            "commercial_status": "not_supported",
            "limitations": "Static estimated rail costs; excludes initial wait, access and egress; not live."}


# EMBEDDED_DATA_INSERTION


def main():
    try:
        if len(sys.argv) > 2:
            raise ProviderError("invalid_input", "Provide one JSON argument or JSON on stdin")
        raw = sys.argv[1] if len(sys.argv) == 2 else sys.stdin.read(32769)
        if len(raw) > 32768:
            raise ProviderError("invalid_input", "Request too large")
        output = agensi_run(json.loads(raw))
    except ProviderError as exc:
        output = exc.as_dict()
    except (ValueError, TypeError, KeyError) as exc:
        output = {"status": "error", "code": "invalid_or_unavailable", "reason": str(exc)}
    except Exception as exc:
        output = {"status": "error", "code": "execution_failed", "reason": type(exc).__name__}
    print(json.dumps(output, ensure_ascii=True, allow_nan=False))
    return 0 if output["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
