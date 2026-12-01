# D: static transport graph search

The initial provider uses the existing six-station illustrative Sinbundang fixture and a separate coordinate asset, with standard-library Dijkstra once per distinct origin station. No key, HTTP calls or third-party libraries. Only station-to-station running time is modeled, with symmetric edges; no access, waiting, live traffic or real timetable claim. Origins must be matching stations within 100 m of bundled approximate coordinates. Unsupported modes are rejected, not substituted.

D evaluates all nodes and returns up to five ranked station-point candidates. C can reuse these observations to compute a discrete shared-reachability set; A/B are unsupported for this provider because arbitrary coordinates cannot be evaluated. Graph clustering, area boundaries and general transit network data are later work. The station region ID enables cross-method comparison without duplicate claims.

Run the static fixture and geometry example using scripts/meetpoint.py from ChatGPT's code execution environment. All methods are represented in the result. No production provider, complete regional coverage or actual installed plugin test is claimed. Future data ingestion requires license and provenance review.
