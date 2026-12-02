# Phase 2 integration stack

Base: v0.1.2 preview. Preserve Phase 1 entry point and the existing six Provider roles. Historical integration plan; Skills-only delivery is superseded by #23.

## A — common contracts
- Capabilities live in core and are re-exported from contracts, avoiding an import cycle.
- Geometry can evaluate coordinates on demand; web evidence is fixed observations; static graph can evaluate arbitrary subsets of its finite catalog, not arbitrary coordinates.
- Preserve original origins. Explicit station access points list line nodes; access cost is unknown, never silently zero. Existing 1 km station identity tolerance is retained, not a walking/access model.
- Structured station errors subclass ValueError; existing callers still catch them.
- Cost estimated flag is true for experimental graph costs, false for computed geometry, optional for sourced web observations. Legacy providers can omit it. Reject mixed time bases for complete cost vectors.
- Existing ranking defaults remain. An explicit mean_cap allows a shared reference without changing objective order.

## B–E planned
B: independent discrete search and common reference, benchmark after search.
C: straight-line target buffers and method membership.
D: web evidence ingestion only, separate from travel ranking.
E: orchestration and runtime manifest (server staging verification retained; historical bundle packaging retired).

Operational sample strategy, B refinement defaults and C thresholds are experimental. Never use A's full rows to guide B. No final commercial weighting policy.
