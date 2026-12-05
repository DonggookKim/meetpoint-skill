# Static transit evidence — Incheon lines 1 and 2

## Acquisition

- File: `incheon-operator-segment-times-20261205.csv`.
- Source: Incheon Transit Corporation (인천교통공사), [도시철도 운영개요, 1·2호선 운영역 현황](https://www.ictr.or.kr/main/railway/intro.jsp).
- Checked: 2026-12-05 (KST). Source table publication/effective date is not given; not a claim of real-time or independently measured performance.
- Extracted only factual adjacent-segment time values (minutes:seconds converted to integer seconds) and joined to the existing graph's line and station codes. No copied descriptions, imagery or entire webpage. Source attribution retained. The page does not state a specific redistribution license for this table; confirm applicable reuse terms before public distribution or runtime promotion.
- Line 1: I107–I139, line 2: I201–I227. Operator code suffixes were cross-checked against existing line-specific codes (31xx / 32xx) and station names; names in CSV come from the baseline. No fuzzy matching or cross-line join.

## Coverage against the existing graph

Baseline: `data/transit/kr-seoul/station_nodes.csv`, `station_edges.csv` (upstream subway-etl commit 94d33a0e809f9afbd2f7c3829e88acbae1ca8e6a).

| Line | Observations | Matching existing directed edges | Baseline forward sum (s) | Operator sum (s) | Mean absolute difference (s) | Max absolute difference (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Incheon 1 | 32 | 64 | 3055 | 2970 | 17.03 | 49 |
| Incheon 2 | 26 | 52 | 2459 | 2461 | 17.31 | 55 |

All 58 adjacent pairs match an existing RIDE edge in both directions; all 116 existing directed edges are ESTIMATED. The source lists only one value per adjacent pair, not independently measured values in both directions. The 116 edges are candidates for further calibration, NOT 116 verified directional travel-time replacements. No missing station was identified in these two lines relative to the source table.

## Promotion gate

This is an evidence-only data acquisition slice. Do not change the runtime graph, dataset identity, source enum or cost profile in this PR. Existing graph uses arrival-to-arrival elapsed time including intermediate dwell. The operator table labels adjacent running time but does not explicitly establish the same dwell or directional semantics. Verify those semantics with operator schedules, check direction-specific differences and validate representative routes before replacing ESTIMATED weights. Do not relabel these as TIMETABLE or actual observations without that evidence.

Remaining collection candidates: official national urban rail station and operation standards (https://www.data.go.kr/data/15013205/standard.do and https://www.data.go.kr/data/15013206/standard.do), Seoul transfer observations (https://www.data.go.kr/data/15044419/fileData.do), Shinbundang operator travel time (https://www.shinbundang.co.kr/index.jsp?open_main=1&open_sub1=4&open_sub2=2&pageID=%2Fdxline%2Fdxline3_2.jsp), and Busan official interstation data (https://www.data.go.kr/data/3033564/fileData.do). These are leads only; no file acquired or runtime coverage claimed for these sources.

Scheduled refresh and Blob provisioning are deferred per the 2026-12-05 decision; prioritize static evidence acquisition and compatibility review.

## P0 follow-up: Shinbundang operator and Seoul Metro transfer sources (2026-12-05)

### Shinbundang

- Official operator: https://www.shinbundang.co.kr/dxline/dxline3_2.jsp (전체 소요 시각표).
- Acquired 30 directed adjacent times for all 15 pairs / 16 stations (D004–D019), stored in `shinbundang-operator-directional-times-20261205.csv`. Source uses station names; matched uniquely to baseline codes. All 30 directed RIDE edges were ESTIMATED. The public timetable has no explicit effective date or reuse terms for the table; retain attribution, verify terms before promotion.
- In station order Sinsa → Gwanggyo: published adjacent sum 2094 seconds; reverse 2102 seconds. Baseline in each direction: 2117 seconds. End-to-end table cells: 2514 and 2522 seconds respectively, each exactly 420 seconds more than the adjacent sum (14 intermediate stations × 30 seconds). This is strong evidence of a uniform intermediate dwell allowance in the published model, not a separate measured dwell dataset. The two end-to-end times match the pair of published operating times, although the page's directional labels for the operating plan appear reversed relative to the matrix; use explicit origin/destination names from matrix cells rather than directional labels.
- Adjacent time vs baseline mean absolute difference 32.07 s, maximum 158 s. Do not compare or substitute without accounting for dwell; do not add a dwell to the last arrival indiscriminately. A later validation PR should define cost composition and compare multiple non-adjacent OD pairs.

### Seoul Metro transfer evidence

Official catalog sources:
- https://www.data.go.kr/data/15044419/fileData.do and https://data.seoul.go.kr/dataList/OA-13290/F/1/datasetView.do : walking distance and time estimated using 1.2 m/s. Catalog lists a newer 145-row release (2025-12-31, and later metadata suggests 2026-08-31), not acquired here.
- https://www.data.go.kr/data/15098252/fileData.do : detailed shortest-transfer route / train-door time, 2026-03-03 release, 1024 rows, with some blank times. Both public catalog records indicate unrestricted reuse; preserve Seoul Metro attribution. Individual walking speed and source direction/door information limit interpretation.

Official download endpoints could not be opened in the current environment. Acquired actual files from public archival mirror `handokei/subway-now`, pinned pre-column-removal commit `aee742824326455e1d11e09ea78a31204b429663` (see https://github.com/handokei/subway-now/pull/1492). Stored the two unmodified UTF-8 mirror files in `raw/`; verified stored Git blob SHA-1 equals mirror blob SHA-1, NOT an independently verified official original hash.

| File | Mirror blob | Rows |
|---|---|---:|
| raw/seoul-metro-transfer-distance-20250331.csv | ddeb47b2a05fe1b09e2959e66efb5ab20db27ea6 | 140 |
| raw/seoul-metro-transfer-route-20260303.csv | d5d17c922db722c933e4814da8c763ec28e512b7 | 1024 |

Normalized evidence below comes from the mirror's later slim copies (retains selected fields; detailed-route line labels inferred by that project's preprocessing, not official identifiers). Keep source rows and match status; no fuzzy station matches, ambiguous / missing / same-line rows not forced, only unique line+station matches and existing directed TRANSFER edges. Explicit aliases map source line names to graph line keys, and Seoul역 to Seoul; no inference from a bare station code.

| Normalized file | Slim source blob | Rows | Matched rows | Unique edges | ESTIMATED edges |
|---|---|---:|---:|---:|---:|
| seoul-metro-transfer-walk-times-mirror-20250331.csv | fbdaa2393c2c56603f86cc17f893aaad15c10476 | 140 | 132 | 132 | 0 |
| seoul-metro-transfer-route-times-mirror-20260303.csv | 4325c041362e1838d83145ca1f2145bed4b39f6f | 996 | 896 | 226 | 63 |

The 140-row set has 5 unresolved station joins and 3 same-line rows. The 996-row set has 29 unresolved stations and 71 missing line labels. The slim detailed copy has 28 fewer rows than its archived full file; do not represent it as full official source. Review original direction/door fields and line mapping, missing time, duplicated rows and implausibly low values (including zero seconds) before choosing a representative cost. Existing transfer weights combine walking, target-line wait and a preference penalty; these data cannot simply replace the full edge cost. No change to runtime.

### P0 coverage

Incheon 116 and Shinbundang 30 existing ESTIMATED RIDE edges plus 63 distinct ESTIMATED TRANSFER edges from the detailed transfer mirror give 209 unique estimated-edge calibration candidates (28.5% of baseline 734). The other 132 matched transfer edges are cross-check evidence, not additional ESTIMATED candidates. Counts do not imply successful replacement. All source/license, directional mapping and time semantics review gates remain. The newest official transfer originals still need direct acquisition and comparison. No cron, Blob, runtime manifest, graph weights or production changes.

## Official source acquisition follow-up — 2026-12-05

This section supersedes earlier statements that the latest official files could not be acquired. The machine-readable [official source evidence manifest](../../official-source-evidence-manifest.json) is the source inventory (13 official files, 10,437 source records including overlapping releases/records). No runtime manifest or graph weights are changed.

- 2026-08-31 official Seoul Metro transfer distance/time: 145 rows, CP949 decoded to UTF-8, original download SHA-256 recorded. This is the newer release of the 140-row mirror.
- 2026-09-01 official detailed transfer route CSV: 1,024 rows, exact original CP949 bytes verified by Git blob. Supersedes the archived 2026-03-03 mirror as the acquisition priority; compare schema/route codes and durations before promotion.
- Seoul Metro 2024-08-10 interstation time/distance: 279 rows (includes station/line start records; not 279 unique edges). The 2026-08-26 interstation-distance release has 279 rows but no travel-time column.
- National Railroad Authority 2026-06-30 distance evidence: AREX 14, Gyeongui-Jungang 58, Gyeonggang 12, Suin-Bundang 63, Suin 63, Shinbundang 16 rows. These are distance-only sources; Suin overlaps the Suin-Bundang catalog. Validate order, station IDs and direction semantics; do not invent travel times.
- National urban rail station (898), line (33) and operation (7,553) standard datasets: complete responses matched the portal's announced counts, losslessly compressed from original JSON under `data/transit/kr-national/evidence/raw/`. Row-level reference dates are from 2019–2021, even though portal metadata is newer. Historical evidence only, not current nationwide coverage.
- All 12 newly committed original CSV/gzip blobs matched the locally computed Git blob SHA-1. The earlier 145-row CSV is transcoded, so its original CP949 hash refers to the download, not repository bytes. Catalog reuse range unrestricted for the public data entries; preserve attribution. Operator HTML sources still require individual reuse review.

Acquisition blockers: official 2026-09-01 Seoul Metro full timetable download timed out twice after discovery of the public download attachment; not acquired. Korail timetable landing is JS, no timetable file acquired. AREX official page confirms end-to-end scheduled times (59 and 66 minutes to terminals 1 and 2; some services longer), not an adjacent-time matrix; no additional weight file created. Gimpo city and GTX operator pages did not yield usable tables in the Firecrawl session. Source leads in #45. Existing production graph remains unchanged; source row counts are not proof of coverage or successful weight replacement. Do not merge as a production graph upgrade until mapping, dwell/transfer/wait semantics, coverage, licensing and regression tests are verified.

## Runtime-ready static enrichment — 2026-12-05

This supersedes the earlier evidence-only status. The user chose practical quality verification during use; build a conservative candidate snapshot now, without changing the engine algorithms or the deployed main branch.

- Builder: `python tools/build_seoul_enrichment.py` (offline, deterministic); `--check` compares generated files. Existing canonical runtime manifest builder is still used to verify ordering and all runtime files.
- Published files in this PR: `skills/meetpoint/assets/kr-seoul-{station_nodes.csv,station_edges.csv,transit-metadata.json}`. Dataset ID `kr-seoul-enriched-20261205`. Existing `seoul-*` assets remain untouched for fixed legacy regressions and direct skill/CLI calls; the MCP general recommend selects the manifest-bound kr-seoul snapshot by default. The existing regional provider reports age-based freshness (a stale label does not disable the pinned data); no scheduled refresh or Blob infrastructure was introduced.
- 801 nodes, 1,900 directed edges, 659 targets; all node IDs, edges and physical target mapping preserved. 416 directed edges have enhanced source provenance; 392 actually change seconds, 24 retain their seconds. 406 former ESTIMATED edges (144 OPERATOR_ESTIMATED, 262 DISTANCE_ESTIMATED); 10 former GTX transfer edges become WALK_ESTIMATED. Remaining bare ESTIMATED count 328. These remain estimated costs, not measured journey times.
- Incheon 1/2 (64/52 directions): symmetric published adjacent-segment proxy, dwell semantics unspecified. Shinbundang (28/30): directional published adjacent value + 30s dwell proxy inferred from full OD matrix; two conservative ratio outliers retained. Operator numeric evidence is attributed, individual reuse terms still unconfirmed; review before distribution. Seoul Metro 2024 time/distance source examined but no eligible additional ESTIMATED edge passed selection.
- Distance sources: AREX 26, Gyeongui-Jungang 106, Gyeonggang 22, Suin-Bundang 108 directed edges; use published adjacent distance divided by original representative commercial speed (55 or 50 km/h, including dwell). Pair must already exist; validate next/previous distance agreement where supplied. Reject unmatched/ambiguous nodes, non-estimated ride edges and ratios outside 0.5–2.0; no new links. This range is a provisional guard, not proof of accuracy.
- GTX-A 10 transfer directions at Seoul, Yeonsinnae and Suseo: official walk seconds + original target-line half-headway + 180s preference penalty (adjusted subtracts the penalty). Reverse proxy only when explicit reverse value unavailable; no use of zero or ambiguous door-level data. Preserve already sourced timetable/shared/manual transfers. GTX-A ride edges retain GTX source.
- Per-edge provenance and before/after weights: `graph-enrichment-audit.csv`. Detailed transfer source, national historical files, redundant distance files and station inventory remain raw evidence pending safe joins; they are not silently activated. Source rows are not a coverage claim.

### Executed checks (source code commit f89105aaebf18091bcb2ce475aae783ed78a2062)
- Actual offline graph builder and canonical manifest checks passed; all 49 engine regression tests passed; runtime staged 30 files.
- Earlier equivalent graph (commit 4598c69fe5dd77f07750800131f51af5ceca6e95 before manifest-order-only fix) loaded with actual NetworkX 3.5 / Python 3.11.2: 801/1900/659, same topology and target mapping; raw/adjusted recommendation executed (four real Dijkstra computations each, A/C/D ok, B partial from budget); signed commercial fixture attached with same ranking and dataset. Old fixed ranking hashes unchanged.
- Enriched ranking SHA-256: raw `634db2df6bf9ac5f7128bbce282c1c75b40a1b07a0b9639e023dfbccac44ee21`; adjusted `6ea565b50313c61b1d22b616a372d1a7e56db734b690084c1b169f2238e5d994`. Dataset SHA-256 `d0f6af358d69164f866579a461b318b674238185d5ddeaeaf4025b9243799f1e`.
- These checks used Python 3.11/NetworkX 3.5 in an isolated execution environment, not the production Python 3.13/NetworkX 3.7 environment. Full Flask HTTP suite and actual Vercel Preview not yet run; no merge or production deployment. Recommendation accuracy remains for practical evaluation.
