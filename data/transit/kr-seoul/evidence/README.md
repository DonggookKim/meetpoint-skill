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
