# Finite target search (Phase 2 B)

A evaluates the complete supplied catalog. B splits the local catalog spatially by the widest scaled coordinate dimension, samples representative targets, then independently refines cells within its total logical evaluation budget. Every fourth refinement explores the largest unresolved cell. Initial defaults 32 sample targets and 256 total B evaluations are experimental. B runs first; A may reuse its cache, never the reverse. No new routing algorithms.

C intersects discrete reachable targets using the maximum participant cost against an explicit common threshold or 1.2 times the observed minimax. No isochrone polygon. D intersects participant graph-reachable target groups, using existing NetworkX shortest paths and target mapping; A and D can agree.

A/B/D use one cap: explicit, common initial sample (operational default), or benchmark full-catalog cap **after** B has run. B's decisions use only initial sample and refinements. Benchmark reranks only evaluated rows, measures top-K recall/misses against A. No complete reference sample means no operational ranking unless an explicit cap is supplied. C uses a separate threshold. No claim of continuous/global optimality. B unsupported for fixed web evidence, which cannot query new candidates adaptively. All method counts are logical evaluated targets; shared cache and graph route computations are reported separately. Local catalog longitude partition is not designed for antimeridian crossing.

The output uses point-only representatives; actual Meeting Region generation comes in C. Legacy algorithms and entry point are retained.
