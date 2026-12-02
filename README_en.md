# MeetPoint

[한국어](README.md) | **English**

A ChatGPT Plugin for finding fair and efficient meeting areas from multiple origins. Development includes both standalone Skills-only and remote Cloudflare MCP execution paths.

**Current version: v0.2.0 — Phase 2 Provider integration.** The target-oriented engine, six Provider roles, A–D search, meeting region generation and native-web commercial evidence are integrated. Developer CI and original runtime restoration have been validated; installed v0.2.0 web/mobile acceptance and public Plugin distribution are not yet verified.

## Execution paths (2026-12-02)

- **Standalone Skills-only:** existing v0.2.0 execution path.
- **Cloudflare MCP:** adopted as the preferred remote path for Instant where available. The fixed four-station PoC executed successfully; general inputs and full recommendation outputs remain development targets. It does not replace the standalone distribution.

[Execution and release process (Korean)](docs/EXECUTION_AND_RELEASE.md) · [Cloudflare PoC](serving/cloudflare/README.md) · [General support #23](https://github.com/DonggookKim/meetpoint-skill/issues/23)

## What MeetPoint does

- Accept multiple participant origins and travel modes, preserving original locations.
- Discover destination Targets (such as physical subway stations) and acquire comparable movement costs.
- Search for fair meeting candidates using four complementary methods, with explicit support and coverage status.
- Generate configurable straight-line meeting regions around shortlisted Targets and deduplicate by Target ID.
- Collect native ChatGPT web evidence about restaurants, cafes or other relevant facilities in selected regions. Travel ranking and commercial evidence remain separate.

The objective is destination selection, not building a routing engine. MeetPoint reuses existing data and libraries ; the standalone distribution does not require a user API key, external Plugin, MCP server, hosted service, Work mode or user-side CLI.

## Example requests

- "Recommend meeting areas for three people traveling by subway from Hongik University, Gangnam and Jeongja stations."
- "Compare fair meeting areas and nearby restaurant and cafe evidence for people departing from Seoul, Jamsil and Suwon stations."
- Compare supplied custom destinations by straight-line distance, or by explicitly sourced comparable route observations when available.

These are candidate-region recommendations, not verified live itineraries, reservations or final venue rankings.

## Architecture

```text
User input
  -> Origin Provider + Target Provider
  -> Distance Provider / Graph Provider
  -> A–D Target search + common Evaluation / Ranking
  -> Target deduplication
  -> Meeting Region Provider
  -> Commercial Area Provider
  -> Method-labeled candidates + independent commercial evidence
```

| Provider | Responsibility | Initial implementation |
| --- | --- | --- |
| Origin | Original origin and network access points | DirectOriginProvider |
| Target | Candidate catalog | StationTargetProvider, CustomTargetProvider |
| Distance | Comparable movement costs | GeometryProvider, EvidenceProvider, GraphDistanceProvider |
| Graph | Network, weights and target mapping | StaticTransitGraphProvider |
| Meeting Region | Spatial boundary around a selected Target | TargetBufferProvider (S1) |
| Commercial Area | Source-linked observations and coverage | WebCommercialAreaProvider |

Contracts, catalogs, ranking, orchestration and runtime restoration are separate from the Provider roles. A station catalog is shared data, and physical stations are distinct from station-line graph nodes. A nonstation origin is not silently moved to the nearest station.

See [Phase 2 architecture](docs/PHASE2_ARCHITECTURE.md) and [runtime input contract](skills/meetpoint/references/input.md).

## Search and scoring

| Method | Phase 2 behavior |
| --- | --- |
| A — Exhaustive | Evaluate every Target in the supplied finite catalog |
| B — Hierarchical | Independently refine spatial candidate groups within a logical evaluation budget |
| C — Reachability intersection | Find discrete Targets within every participant's cost limit |
| D — Transport graph | Intersect graph-reachable Target groups using existing shortest-path results |

A/B/D use a shared reference mean cap (default 20% slack over the initial sample minimum; explicit cap and post-hoc exhaustive benchmark are also supported). Rank eligible complete cost vectors by population standard deviation, then mean, maximum and stable Target ID. C has an independent reachability threshold. Meters and seconds or incompatible time bases are never mixed.

The same cache and NetworkX shortest paths can be reused across methods. B executes before A and never uses A's exhaustive results for discovery. Its initial sample size (32), total evaluation budget (256) and recall are experimental. A and D may produce identical results. Unsupported methods are reported explicitly. No continuous isochrone or global optimum beyond the declared domain is claimed.

| Workflow | A | B | C | D |
| --- | --- | --- | --- | --- |
| Phase 2 Seoul station graph | Yes | Bounded | Yes | Yes |
| Phase 2 custom Targets + geometry | Yes | Bounded | Yes | No |
| Phase 2 fixed native-web route evidence | Evidence-dependent | No | Evidence-dependent | No |
| Legacy geometry lattice | Yes | Yes | Yes | No |
| Legacy fixed web evidence | Evidence-dependent | No | Evidence-dependent | No |
| Legacy six-station illustrative transit | No | No | Yes | Yes |

See [finite target search](docs/TARGET_SEARCH.md), [distance contract](docs/DISTANCE_CONTRACT.md) and [search research](docs/REGION_SEARCH.md).

## Transit data and limitations

The Seoul-area snapshot is attributed to [subway-etl](https://github.com/minseok852/subway-etl), upstream commit `94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a`: 801 station-line nodes, 1,900 directed edges, 25 lines and 659 provisional physical station groups. The intended refresh cycle is semiannual (June/December). NetworkX multi-source Dijkstra computes paths once per participant.

- `raw`: original graph edge weights.
- `adjusted` (default): remove the subjective 180-second ordinary-transfer penalty, retaining other estimated ride, transfer walking and waiting costs; shared-platform transfers are unchanged.
- Both are experimental static graph costs, not current door-to-door trip times. Initial boarding wait, access/egress, service changes and live delays are not modeled.
- Graph mode currently requires explicit supported transit-station origins. For other origins/modes use compatible actual web evidence or separate straight-line analysis, not inferred route times.

See [snapshot provenance and limitations](data/transit/kr-seoul/README.md).

## Meeting regions and commercial evidence

S1 uses a configurable 500 m straight-line radius (not walking distance). Identical Targets are deduplicated while preserving every method/rank membership. S2–S5 remain future work.

The orchestrator creates a bounded commercial search plan (default eight unique regions). ChatGPT searches only selected regions, reuses matching results and passes source-linked observations to the original Python engine. No direct Python HTTP calls or bundled operational commercial dataset. Evidence is `ok`, `partial` or `unknown`; unverified coordinates are not asserted to be inside the region. Search hits are not an inventory. Commercial weighting, suitability scoring and venue-level route rescoring are not finalized.

See [meeting regions](docs/MEETING_REGIONS.md) and [commercial evidence](docs/COMMERCIAL_AREAS.md).

## Installation and runtime

The intended personal Plugin ZIP contains `plugin.json` and `skills/meetpoint/SKILL.md` at their direct-root paths, plus the skill scripts, assets, references and generated verified bundle. Download a built Plugin artifact rather than the generic GitHub source archive. Developer packaging instructions:

```bash
python tools/build_runtime_manifest.py --check
python -m unittest discover -s tests -v
mkdir -p dist/meetpoint
cp -a plugin.json skills dist/meetpoint/
find dist/meetpoint -type d -name __pycache__ -prune -exec rm -rf {} +
python tools/build_runtime_bundle.py --output-dir dist/meetpoint/skills/meetpoint/references
(cd dist/meetpoint && zip -r ../meetpoint.zip plugin.json skills)
```

Developer tests require Python and NetworkX; end users do not run these commands. Installed files may not be directly mounted in native Python. Use the [verified compressed bundle](skills/meetpoint/references/runtime-bundle-restore.md) by default, or [raw restoration](skills/meetpoint/references/runtime-restore.md) for debugging. Verify the manifest and selected profile; never substitute reconstructed algorithms. The graph runtime requires NetworkX to be available in native Python.

## Validation baseline

The Phase 2 integration stack (#14–#18) passed 61 developer tests, including legacy regression, graph scenarios, structured errors, custom Target fixtures and raw/bundle restoration. [Integration CI](https://github.com/DonggookKim/meetpoint-skill/actions/runs/46608142800) and [packaging CI](https://github.com/DonggookKim/meetpoint-skill/actions/runs/46608132835) record the preview baseline; installed release acceptance is separate.

| Scenario | A/D top Target | B Top-5 recall | A/D complete | B evaluated |
| --- | --- | --- | --- | --- |
| Hongdae Entrance / Gangnam / Jeongja (raw) | Oksu | 60% | 659/659 | 256 |
| Hongdae Entrance / Gangnam / Jeongja (adjusted) | Oksu | 60% | 659/659 | 256 |
| Seoul / Jamsil / Suwon (adjusted) | Gwacheon | 100% | 659/659 | 256 |

These are benchmark-mode static graph results, not real trip-duration estimates. Three shortest-path computations per scenario are reused. The reduced logical B evaluations do not imply an equivalent routing speedup.

## Roadmap

- [#19 — Continuous Target search quality](https://github.com/DonggookKim/meetpoint-skill/issues/19): improve candidate discovery, shared reference calibration and quality/cost benchmarking against exhaustive search.
- [#13 — Runtime performance](https://github.com/DonggookKim/meetpoint-skill/issues/13): cold-start bundle delivery and Instant/Free compatibility; separate from Provider development.
- Validate installed v0.2.0 in ordinary ChatGPT web/mobile; develop on High and improve Instant reliability, verify Free separately.
- Expand catalog/Provider coverage and access-point routing; investigate S2–S5 and evidence-based commercial suitability without arbitrary weighting.
- [#1 — Alternative search research](https://github.com/DonggookKim/meetpoint-skill/issues/1): deferred until justified by benchmark evidence.

## Research references

[Distance Provider research](docs/DISTANCE_PROVIDERS.md) and [Region search candidates](docs/REGION_SEARCH.md) retain prior investigations, including Halfway, rendezvous-mcp, r5py and Mapbox Agent Skills. External projects are research references, not mandatory runtime dependencies.
