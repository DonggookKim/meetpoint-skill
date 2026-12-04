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
