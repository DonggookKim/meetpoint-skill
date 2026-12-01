# A: finite grid search

Uses a local equirectangular metric grid around the origins, with a configurable margin. Rejects large/polar domains or over 4096 cells. The script scores all finite lattice centers; complete points within the mean slack are joined using four-neighbor connectivity and represented by their best measured center. Extents are not verified polygon boundaries. No global optimum claim.

Run `python skills/meetpoint/scripts/meetpoint.py --input examples/straight-line.json`. For web evidence, set provider=web_evidence, common time_basis, and prepare_only=true to output exact candidate IDs and coordinates. Use native web search only for a bounded subset of actual route evidence, then submit evidence records and prepare_only=false. Missing rows are explicitly incomplete; do not invent values. No external API is called. Later methods share the same evaluator.
