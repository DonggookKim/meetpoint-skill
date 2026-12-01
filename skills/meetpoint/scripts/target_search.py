"""Phase 2 finite Target Catalog search; keep Phase 1 lattice methods unchanged."""
import math
from time import perf_counter

from core import Evaluation, MAX_CANDIDATES, number, ranking, result


def _bounded_int(value, name, minimum=1, maximum=MAX_CANDIDATES):
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError("invalid " + name)
    return value


def _key(row):
    return row["sd"], row["mean"], row["maximum"], row["point"]["id"]


def _complete(rows):
    return [r for r in rows if "mean" in r]


def _cap(rows, slack):
    complete = _complete(rows)
    return min(r["mean"] for r in complete) * (1 + slack) if complete else None


def _split(group):
    # Local catalog partition, not a continuous geodesic grid. Longitude is
    # scaled at the group latitude. Explicitly local/non-antimeridian scope.
    lat = [t.point.lat for t in group]
    lon = [t.point.lon for t in group]
    scale = math.cos(math.radians(sum(lat) / len(lat)))
    axis = "lat" if max(lat) - min(lat) >= (max(lon) - min(lon)) * scale else "lon"
    ordered = sorted(group, key=lambda t: (getattr(t.point, axis), t.target_id))
    m = len(ordered) // 2
    return ordered[:m], ordered[m:]


def _representative(group):
    lat = sum(t.point.lat for t in group) / len(group)
    lon = sum(t.point.lon for t in group) / len(group)
    scale = math.cos(math.radians(lat))
    return min(group, key=lambda t: ((t.point.lat-lat)**2 + ((t.point.lon-lon)*scale)**2,
                                      t.target_id))


def _initial_groups(targets, count):
    groups = [list(targets)]
    while len(groups) < count:
        i = min(range(len(groups)), key=lambda i: (-len(groups[i]), min(t.target_id for t in groups[i])))
        left, right = _split(groups.pop(i))
        groups.extend((left, right))
    return groups


def hierarchical_targets(evaluator, groups, representatives, initial_rows, search_cap, budget):
    """Only initial sample + newly queried targets. No exhaustive row input."""
    if len(initial_rows) > budget:
        raise ValueError("initial sample exceeds B budget")
    rows = {r["point"]["id"]: r for r in initial_rows}
    cells = list(zip(groups, representatives))
    refinements = 0

    def priority(cell):
        group, target = cell
        row = rows[target.target_id]
        if "mean" not in row:
            return (2, math.inf, math.inf, math.inf, target.target_id)
        eligible = search_cap is None or row["mean"] <= search_cap + 1e-9
        return (0 if eligible else 1, *_key(row))

    while len(rows) < budget:
        candidates = [i for i, (g, _) in enumerate(cells) if len(g) > 1]
        if not candidates:
            break
        # One in four refinements explores the largest unresolved cell, rather
        # than only exploiting the best observed representative.
        if refinements % 4 == 3:
            i = min(candidates, key=lambda i: (-len(cells[i][0]), cells[i][1].target_id))
        else:
            i = min(candidates, key=lambda i: priority(cells[i]))
        group, previous = cells.pop(i)
        for child in _split(group):
            target = previous if previous in child else _representative(child)
            if target.target_id not in rows:
                rows[target.target_id] = evaluator.evaluate(target.point)
            cells.append((child, target))
        refinements += 1
    return list(rows.values()), refinements, len(cells)


def _regions(rows, by_id, top_k):
    regions = []
    for row in rows[:top_k]:
        target = by_id[row["point"]["id"]]
        regions.append({"region_id": target.target_id, "target_id": target.target_id,
                        "target_name": target.name, "target_type": target.type,
                        "representative": row, "boundary_kind": "target_point_only"})
    return regions


def _ranked(method, rows, by_id, top_k, mean_cap, domain_size, **extra):
    complete = len(_complete(rows))
    ordered = ranking(rows, mean_cap=mean_cap) if mean_cap is not None else []
    if not complete or mean_cap is None:
        status, reason = "unsupported", "no complete costs or shared mean cap"
    elif complete < len(rows) or len(rows) < domain_size:
        status, reason = "partial", "incomplete costs or bounded search"
    else:
        status, reason = "ok", None
    return result(method, status, _regions(ordered, by_id, top_k), reason=reason,
                  evaluated=len(rows), complete=complete, eligible=len(ordered),
                  candidate_count=domain_size, mean_cap=mean_cap, **extra)


def run_target_search(origins, catalog, provider, *, mean_slack=0.2,
                      mean_cap=None, reference_policy="sample", reference_size=32,
                      refinement_budget=256, top_k=5, max_cost=None):
    """A/B/D share cap; benchmark reranks only after B has finished."""
    if len(catalog.targets) > MAX_CANDIDATES:
        raise ValueError("too many targets")
    targets = sorted(catalog.targets, key=lambda t: t.target_id)
    if max(t.point.lon for t in targets) - min(t.point.lon for t in targets) > 180:
        raise ValueError("target search requires local non-antimeridian catalog")
    by_id = {t.target_id: t for t in targets}
    size = len(targets)
    top_k = _bounded_int(top_k, "top_k", maximum=50)
    budget = min(size, _bounded_int(refinement_budget, "refinement_budget"))
    reference_size = min(budget, _bounded_int(reference_size, "reference_size"))
    slack = number(mean_slack)
    if slack < 0:
        raise ValueError("negative mean slack")
    if reference_policy not in ("sample", "benchmark", "explicit"):
        raise ValueError("unknown reference policy")
    if mean_cap is not None:
        mean_cap = number(mean_cap)
        if mean_cap < 0 or reference_policy == "benchmark":
            raise ValueError("invalid or conflicting explicit mean cap")
        reference_policy = "explicit"
    elif reference_policy == "explicit":
        raise ValueError("explicit reference requires mean_cap")
    if max_cost is not None:
        max_cost = number(max_cost)
        if max_cost < 0:
            raise ValueError("negative reachability threshold")

    capabilities = provider.capabilities
    if not capabilities.discrete_targets:
        raise ValueError("provider does not support finite targets")
    evaluator = Evaluation(origins, provider)

    groups = _initial_groups(targets, reference_size)
    reps = [_representative(g) for g in groups]
    initial = [evaluator.evaluate(t.point) for t in reps]
    search_cap = mean_cap if reference_policy == "explicit" else _cap(initial, slack)

    # B is deliberately executed before A, even in benchmark mode.
    started = perf_counter()
    b_rows = []
    refinements = leaves = 0
    if capabilities.adaptive_queries:
        b_rows, refinements, leaves = hierarchical_targets(evaluator, groups, reps, initial,
                                                           search_cap, budget)
    b_time = perf_counter() - started

    started = perf_counter()
    a_rows = [evaluator.evaluate(t.point) for t in targets]
    a_time = perf_counter() - started
    cap = _cap(a_rows, slack) if reference_policy == "benchmark" else search_cap
    a = _ranked("A", a_rows, by_id, top_k, cap, size,
                domain="exhaustive supplied target catalog", search_seconds=a_time)
    if capabilities.adaptive_queries:
        b = _ranked("B", b_rows, by_id, top_k, cap, size,
                    domain="independent hierarchical finite target search",
                    budget=budget, initial_evaluations=len(initial),
                    refinements=refinements, leaf_cells=leaves,
                    budget_exhausted=len(b_rows) < size and len(b_rows) == budget,
                    search_seconds=b_time)
    else:
        b = result("B", "unsupported", reason="provider cannot query adaptive targets",
                   candidate_count=size, evaluated=0, complete=0, mean_cap=cap)

    started = perf_counter()
    complete = _complete(a_rows)
    threshold = max_cost if max_cost is not None else (
        min(r["maximum"] for r in complete) * 1.2 if complete else None)
    reachable = sorted((r for r in complete if threshold is not None and
                        r["maximum"] <= threshold + 1e-9), key=_key)
    c = result("C", ("ok" if len(complete) == size else "partial" if complete else "unsupported"),
               _regions(reachable, by_id, top_k),
               reason=None if len(complete) == size else "incomplete discrete cost field",
               candidate_count=size, evaluated=size, complete=len(complete),
               threshold=threshold, unit=provider.unit,
               threshold_policy="explicit" if max_cost is not None else "1.2_times_sampled_minimax",
               reachable_count=len(reachable), reachable_target_ids=sorted(r["point"]["id"] for r in reachable),
               domain="discrete target reachability; no continuous polygon",
               search_seconds=perf_counter()-started)

    started = perf_counter()
    if capabilities.transport_graph:
        # Use intersection of targets reachable from each participant's graph
        # shortest-path tree, not an arbitrary matrix scan. Reuse cached costs.
        graph_ids = set(provider.reachable_target_ids()) & set(by_id)
        d_rows = [evaluator.evaluate(by_id[i].point) for i in sorted(graph_ids)]
        d = _ranked("D", d_rows, by_id, top_k, cap, len(graph_ids),
                    domain="common graph-reachable target groups",
                    catalog_count=size, graph_reachable_count=len(graph_ids),
                    route_computations=provider.route_computations,
                    search_seconds=perf_counter()-started)
        if not graph_ids:
            d["status"], d["reason"] = "ok", "no shared graph-reachable targets"
    else:
        d = result("D", "unsupported", reason="no compatible transport graph",
                   evaluated=0, complete=0, candidate_count=size, mean_cap=cap)

    output = {"unit": provider.unit, "provider": provider.name, "time_basis": evaluator.time_basis,
              "origins": [o.point.id for o in origins], "catalog_count": size,
              "catalog_source": dict(catalog.source), "catalog_scope": dict(catalog.scope),
              "reference": {"policy": reference_policy, "mean_slack": slack, "mean_cap": cap,
                            "initial_search_cap": search_cap, "sample_ids": [t.target_id for t in reps],
                            "sample_complete": len(_complete(initial))},
              "methods": [a, b, c, d], "unique_evaluations": len(evaluator.cache),
              "route_computations": getattr(provider, "route_computations", None)}
    if reference_policy == "benchmark" and capabilities.adaptive_queries:
        a_ids = [r["target_id"] for r in a["regions"]]
        b_ids = [r["target_id"] for r in b["regions"]]
        common = set(a_ids) & set(b_ids)
        output["benchmark"] = {"reference_top_ids": a_ids, "b_top_ids": b_ids,
                               "missed_top_ids": [i for i in a_ids if i not in common],
                               "top_k_recall": len(common)/len(a_ids) if a_ids else None,
                               "b_evaluated": len(b_rows), "catalog_count": size,
                               "b_executed_before_a": True}
    return output
