"""Phase 2 orchestration, preserving the separate Phase 1 entry point."""
from copy import deepcopy
from dataclasses import asdict

from core import parse_origins, GeometryProvider, EvidenceProvider
from contracts import ProviderError
from station_providers import (StaticTransitGraphProvider, StationTargetProvider,
                               CustomTargetProvider, DirectOriginProvider, GraphDistanceProvider)
from target_search import run_target_search
from meeting_regions import TargetBufferProvider, build_selected_regions
from commercial_areas import WebCommercialAreaProvider


def _resolve(request, transit_graph):
    direct = DirectOriginProvider(transit_graph.catalog if transit_graph else None)
    items, selectors = [], {}
    for raw in request["origins"]:
        row = dict(raw)
        name, selector = row.get("station"), row.get("station_target_id")
        if ("lat" in row) != ("lon" in row):
            raise ValueError("both origin coordinates required")
        if "lat" not in row:
            if not transit_graph or not (name or selector):
                raise ProviderError("origin_coordinates_required",
                                    "explicit station identity or verified origin coordinates required",
                                    origin_id=row.get("id"))
            target = direct.station(name, selector)
            row.update(lat=target.point.lat, lon=target.point.lon, station=target.name)
            selector = target.target_id
        if selector:
            if not transit_graph:
                raise ValueError("station selector requires station catalog")
            selectors[row["id"]] = selector
        items.append(row)
    origins = parse_origins(items)
    return origins, direct.resolve(origins, selectors)


def _distance(name, request, origins, resolved, graph):
    if name == "geometry":
        return GeometryProvider()
    if name == "web_evidence":
        return EvidenceProvider(origins, request.get("evidence", []), request["time_basis"])
    if name == "subway_etl_graph":
        return GraphDistanceProvider(graph, resolved, request.get("graph_weight", "adjusted"))
    raise ValueError("unknown Phase 2 distance provider")


def _commercial_plan(request, selected):
    budget = request.get("commercial_region_budget", 8)
    if isinstance(budget, bool) or not isinstance(budget, int) or not 0 <= budget <= 50:
        raise ValueError("invalid commercial_region_budget")
    purpose = request.get("commercial_purpose", "general meeting")
    categories = request.get("commercial_categories", ["restaurant", "cafe"])
    validated = WebCommercialAreaProvider(purpose=purpose, categories=categories)
    # Prioritize each method's highest-ranked regions in round-robin rank order.
    order = {m: i for i, m in enumerate("ABCD")}
    ordered = sorted(selected, key=lambda x: (min((s["rank"], order[s["method"]])
                                                  for s in x["selections"]),
                                              x["target"]["target_id"]))
    return {"purpose": validated.purpose, "categories": list(validated.categories),
            "region_budget": budget, "selected_region_count": len(selected),
            "regions": [{"region_id": x["region"]["region_id"],
                         "target_id": x["target"]["target_id"], "target_name": x["target"]["name"],
                         "boundary": x["region"]["boundary"]} for x in ordered[:budget]],
            "policy": "bounded union of top method targets; no commercial ranking"}


def attach_commercial(output, commercial=None):
    """Second stage, on the original engine output; no route recomputation."""
    output = deepcopy(output)
    plan = output["commercial_search_plan"]
    supplied = dict(commercial or {})
    if "purpose" in supplied and supplied.pop("purpose") != plan["purpose"]:
        raise ValueError("commercial purpose differs from search plan")
    if "categories" in supplied and list(supplied.pop("categories")) != plan["categories"]:
        raise ValueError("commercial categories differ from search plan")
    provider = WebCommercialAreaProvider(purpose=plan["purpose"], categories=plan["categories"],
                                        **supplied)
    allowed = {x["region_id"] for x in plan["regions"]}
    if (set(provider.searches) | set(provider.observations)) - allowed:
        raise ValueError("commercial search exceeds selected region plan")
    assessments = provider.evaluate_selected(output["meeting_regions"])
    for item in output["meeting_regions"]:
        item["commercial"] = assessments[item["region"]["region_id"]]
    output["commercial_stage"] = {"evidence_kind": provider.evidence_kind,
                                  "evaluated_regions": len(assessments),
                                  "searched_regions": len(provider.searches),
                                  "ranking_combined": False}
    return output


def run(request, *, transit_graph=None):
    """Run the original workflow, optionally reusing a prepared read-only graph."""
    name = request.get("provider", "geometry")
    target_name = request.get("target_provider", "station" if name == "subway_etl_graph" else "custom")
    if target_name not in ("station", "custom"):
        raise ValueError("unknown Target Provider")
    if name not in ("geometry", "web_evidence", "subway_etl_graph"):
        raise ValueError("unknown Phase 2 distance provider")
    if name == "subway_etl_graph" and target_name != "station":
        raise ProviderError("graph_target_unsupported", "subway graph requires station targets")
    needs_catalog = target_name == "station" or any(
        o.get("station_target_id") or ("station" in o and "lat" not in o)
        for o in request["origins"])
    graph = (transit_graph if transit_graph is not None else StaticTransitGraphProvider().load()) if needs_catalog else None
    origins, resolved = _resolve(request, graph)
    catalog = (StationTargetProvider(graph) if target_name == "station"
               else CustomTargetProvider(request["targets"])).discover()
    origin_rows = [{"input": dict(raw), **asdict(item)}
                   for raw, item in zip(request["origins"], resolved)]
    if request.get("prepare_only"):
        return {"workflow": "target_catalog", "stage": "prepare", "provider": name,
                "origin_resolution": origin_rows, "catalog_count": len(catalog.targets),
                "catalog_source": dict(catalog.source),
                "candidates": [asdict(t) for t in catalog.targets]}
    provider = _distance(name, request, origins, resolved, graph)
    options = {k: request[k] for k in ("mean_slack", "mean_cap", "reference_policy",
                                       "reference_size", "refinement_budget", "top_k", "max_cost")
               if k in request}
    output = run_target_search(origins, catalog, provider, **options)
    output.update(workflow="target_catalog", origin_resolution=origin_rows,
                  target_provider=target_name)
    selected = build_selected_regions(catalog, output["methods"],
                                      TargetBufferProvider(request.get("meeting_radius_m", 500)))
    if name == "subway_etl_graph":
        output["graph"] = {"weight": provider.weight, "nodes": len(graph.graph),
                           "edges": graph.graph.number_of_edges(),
                           "metadata": dict(graph.metadata),
                           "cost_semantics": "experimental static graph costs, not trip durations"}
        targets = {t.target_id: t for t in catalog.targets}
        for item in selected:
            t = targets[item["target"]["target_id"]]
            item["route_details"] = [{"origin_id": o.point.id,
                                      "route": provider.route_detail(o, t.point)} for o in origins]
    output["meeting_regions"] = selected
    output["commercial_search_plan"] = _commercial_plan(request, selected)
    return attach_commercial(output, request.get("commercial"))
