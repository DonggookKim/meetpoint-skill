# Phase 2 — target-oriented MeetPoint

Status: integrated in v0.2.0 (PRs #9–#12, #14–#18); search quality and installed Plugin acceptance remain ongoing.

## Scope and invariants

MeetPoint selects useful and fair **destination targets for multiple origins**. Reuse
existing data, routing implementations and web services rather than implementing a
shortest-path engine. Maintain Skills-only distribution for ordinary ChatGPT web
and mobile. No user API key, additional plugin, MCP, hosted service, direct HTTP
from sandbox Python or user-side CLI. Development tooling is not a runtime
dependency. No fabricated route evidence or claims of successful execution.

The six Provider roles are interchangeable interfaces, not necessarily six remote
services. Data Contracts are the interoperability and validation rules (identity,
units, time semantics, provenance, error states). A common catalog is data, not
another Provider.

| Provider | Input | Output | Initial implementation |
|---|---|---|---|
| Origin | user location, travel mode | resolved original location, optional access points | direct resolved point/station |
| Target | scope, origins, target type | catalog of physical destination targets | station catalog; injected test/custom targets |
| Distance | origin, target, time basis | Cost with provenance | geometry, native-web evidence, static graph using NetworkX |
| Graph | region, snapshot | directed graph and target/node mapping | pinned subway-etl snapshot |
| Meeting Region | target, boundary policy | spatial boundary | S1 straight-line 500 m buffer |
| Commercial Area | region, user purpose, observations | evidence and coverage status | native-web evidence ingestion, no direct Python HTTP |

Original origin coordinates are never silently replaced. Explicit station origins
may board any line in the same verified station group. Access-point contract
supports several network entrances; full access routing and mixed-mode access are
future work. Nonstation transit origins require verified access information, not
nearest-station guesses. A direct route observation may already include access.

## Dataset and graph

Use the snapshot staged in PR #9; refresh in June/December, retain source,
license, upstream version, hashes and limitations. Nodes represent (station,line),
not physical meeting targets. A provisional mapping may group same-name nodes
connected by transfer edges, never merge names alone. Keep source station codes
as strings, do not treat upstream row IDs as permanent IDs. Review cross-version
identity and false/omitted transfers before promoting the catalog.

NetworkX provides shortest paths; no custom routing algorithm. Static edge costs
are experimental weighted costs, not verified door-to-door durations. Remove
upstream's 180-second subjective ordinary-transfer penalty for the primary
time-like scenario; preserve raw weights for diagnostics. Shared-platform
transfers have no such penalty. Estimated ride/walk/wait, absent initial boarding
wait, express and live service changes must remain explicit. Missing/unreachable
costs cannot be replaced by guessed values. Do not mix meters and seconds or
incompatible time bases.

## Search and common evaluation

A: exhaustive ranking of finite supplied Target Catalog.
B: independently sample representative targets in geographic cells, then refine
promising cells within a logical evaluation budget; no A results as input.
C: intersect discrete observed reachable targets; no continuous isochrone claim.
D: use graph-reachable target groups from participant shortest-path results.
D requires a compatible graph; never label an ordinary matrix scan as D.
A and D may legitimately agree; report logical evaluations separately from
underlying route computations and physical data retrieval.

A/B/D share a reference mean cap determined by a common initial sample (or a
provided explicit cap); score by population SD, then mean, max, stable ID.
C additionally reports its max-cost threshold and reachability count; preserve
its reachability mask and identify different eligibility. In benchmark mode use
A's complete catalog results **after** searches for quality comparison; B must
not access A's full cost rows. No global optimum beyond declared catalog and
observed costs. The initial mean slack of 20% is experimental.

## Region and commercial evidence

Deduplicate selected targets by target ID and retain algorithm membership.
S1 defines a straight-line 500 m radius, not a walk network polygon or observed
commercial boundary. Commercial Area Provider gathers actual web evidence only
for selected regions (and may feed a future S2-S5 region implementation).
Do not confuse search hits with complete POI counts. Missing evidence is unknown,
not proof of absence. Keep commercial and travel assessments separate.

## Delivery

Stack PRs with each child based on the previous head branch. Merge into main only after user-approved integration review. Keep legacy fixtures, invocation and tests.
Regenerate runtime manifest after script/asset changes. Preserve verified direct
file restoration and validate a compressed runtime bundle independently.
Package only the plugin manifest and skill directory for personal installation
review; retain development tools and staging data in repository. Real installed
Plugin web/mobile acceptance is a user review gate, not a developer-test claim.
