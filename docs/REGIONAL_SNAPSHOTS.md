# Regional snapshots (#42)

MeetPoint selects meeting regions in advance. It does not provide live travel
conditions or real-time navigation. Keep the existing GraphProvider.load(),
StationTargetProvider, GraphDistanceProvider and A–D contracts.

## Implementations

- StaticTransitGraphProvider: existing pinned Seoul graph, IDs and weights.
- RefreshedTransitGraphProvider: operator-published normalized regional snapshot,
  loaded through the same graph logic and identity scoped by region.
- MCP recommend accepts an optional region ID, default kr-seoul. The published
  refreshed asset set for that region takes precedence. If no refreshed Seoul
  assets exist, use the bundled static Seoul baseline. A partial or invalid
  publication fails explicitly; no substitution across regions. Each request
  uses one graph and one cost basis. Fixed/debug probes remain static.
- Signed commercial context is associated with the actual dataset digest and
  reconstructed from that dataset's catalog, not the Seoul catalog by default.

## Publishing

Stage three files in skills/meetpoint/assets for a region such as kr-busan:
<region>-station_nodes.csv, <region>-station_edges.csv and
<region>-transit-metadata.json. Include all three in the runtime manifest
with byte lengths and SHA-256. The existing Vercel build verifies and stages
them. The refreshed provider expects the same normalized CSV/metadata format
as the existing Seoul data, with explicit region, cost_profile=subway_etl_v1,
acquired_date (ISO date), dataset identity, upstream provenance and license.
The cost profile includes the existing ordinary-transfer 180-second adjustment;
do not label incompatible weights as that profile. Review mapping and license
before publishing. Do not use synthetic test fixtures as real datasets.

Freshness is acquisition age, not proof of real-world data recency.
The provider constructor permits a refresh interval; the MCP initial default
is seven days. Stale but valid data is served with an explicit stale status,
not silently treated as current. Invalid/missing data fails closed.
A future acquisition pipeline can publish updates daily, weekly or less often
as appropriate. No automatic download/scheduler, storage service, actual
non-Seoul dataset or live API is included in this first code slice.
Asset publication currently requires a new verified build/deployment; no
request-time external network lookup. Review operating costs before adding
external persistence or paid services.

## Acceptance

Run the original engine regressions, manifest staging and Vercel transport
suite (including synthetic regional snapshot, invalid/missing assets,
unchanged default Seoul rank hash and signed commercial parity).
Actual non-Seoul support needs a real source and independent validation.
No unsupported cross-region trips, guessed cost or live time claims.
