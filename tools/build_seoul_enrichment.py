"""Build an offline, reproducible Seoul graph enrichment; no runtime network I/O."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "skills/meetpoint/assets"
EVIDENCE = ROOT / "data/transit/kr-seoul/evidence"
RAW = EVIDENCE / "raw"
MANIFEST = ROOT / "skills/meetpoint/references/runtime-manifest.json"
AUDIT = EVIDENCE / "graph-enrichment-audit.csv"
DAY = "2026-12-05"
# Same representative speeds, waits and preference penalty as pinned subway-etl.
SPEED = {"인천국제공항선": 55, "경의·중앙선": 50, "경강선": 50, "수인분당선": 50}
HEADWAY = {"2": 3, "5": 4, "7": 4, "경의·중앙선": 15, "경춘선": 20,
           "수인분당선": 8, "신분당선": 6, "인천국제공항선": 10,
           "서해선": 12, "경강선": 12, "GTX-A": 15}
LINE = {"공항철도": "인천국제공항선", "경의중앙선": "경의·중앙선",
        "우이신설선": "수도권 경량도시철도 우이신설선",
        "신림선": "수도권 경량도시철도 신림선", "김포골드라인": "김포도시철도",
        **{f"{i}호선": str(i) for i in range(1, 10)}}

def blob(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()

def rows(path, encoding="utf-8-sig"):
    return list(csv.DictReader(io.StringIO(path.read_bytes().decode(encoding))))

def csv_bytes(records, fields):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue().encode("utf-8")

def norm(name):
    name = re.sub(r"\s*\([^)]*\)", "", name).strip()
    return "서울" if name == "서울역" else name

def secs(s):
    if not re.fullmatch(r"\d{1,3}:[0-5]\d", s):
        return None
    m, s = map(int, s.split(":"))
    return m * 60 + s

def build():
    node_bytes = (ASSET / "seoul-station_nodes.csv").read_bytes()
    edge_bytes = (ASSET / "seoul-station_edges.csv").read_bytes()
    meta = json.loads((ASSET / "seoul-transit-metadata.json").read_text(encoding="utf-8"))
    if blob(node_bytes) != meta["upstream_git_blob_sha1"] or blob(edge_bytes) != meta["graph"]["upstream_git_blob_sha1"]:
        raise ValueError("baseline digest mismatch")
    nodes = rows(ASSET / "seoul-station_nodes.csv")
    edges = rows(ASSET / "seoul-station_edges.csv")
    by_id = {n["id"]: n for n in nodes}
    by_code = {(n["line_key"], n["station_code"]): n["id"] for n in nodes}
    by_name = defaultdict(list)
    for n in nodes:
        by_name[(n["line_key"], norm(n["station_name"]))].append(n["id"])
    def find(line, name):
        ids = by_name[(line, norm(name))]
        return ids[0] if len(ids) == 1 else None
    by_pair = {(e["from_node_id"], e["to_node_id"]): e for e in edges}
    audit = []
    changed = set()
    skipped = Counter()
    def apply(a, b, val, kind, src, filename, row_id, note, allowed):
        e = by_pair.get((a, b))
        if not e or e["edge_type"] != kind or e["source"] not in allowed or (a,b) in changed:
            skipped[src] += 1
            return
        old = int(e["seconds"])
        if not 0 < val <= 7200 or (kind == "TRANSFER" and val <= 180):
            skipped[src] += 1
            return
        # Avoid replacing costs with grossly inconsistent values; report omission.
        if kind == "RIDE" and not 0.5 <= val / old <= 2.0:
            skipped[src] += 1
            return
        audit.append(dict(from_node_id=a,to_node_id=b,edge_type=kind,
                          from_name=by_id[a]["station_name"],to_name=by_id[b]["station_name"],
                          from_line=by_id[a]["line_key"],to_line=by_id[b]["line_key"],
                          old_seconds=old,new_seconds=val,old_source=e["source"],new_source=src,
                          evidence=filename,source_row=row_id,assumption=note))
        e.update(seconds=str(val), source=src)
        changed.add((a,b))

    # Operator values are factual numeric observations, not a timetable measurement.
    # Incheon has one value per pair and unspecified dwell: use symmetrically as
    # a representative elapsed proxy, explicitly marked estimated.
    for file, source in [("incheon-operator-segment-times-20261205.csv","OPERATOR_ESTIMATED"),
                         ("shinbundang-operator-directional-times-20261205.csv","OPERATOR_ESTIMATED")]:
        for i, r in enumerate(rows(EVIDENCE / file), 1):
            a = by_code.get((r["line_key"],r["from_station_code"]))
            b = by_code.get((r["line_key"],r["to_station_code"]))
            if not a or not b or by_id[a]["station_name"] != r["from_station_name"] or by_id[b]["station_name"] != r["to_station_name"]:
                raise ValueError("operator station identity mismatch")
            v = int(r["operator_reported_seconds"])
            incheon = file.startswith("incheon")
            # Shinbundang full OD table minus adjacent sums = 30s per
            # intermediate station. Use arrival-to-arrival proxy +30s per
            # edge, consistent with existing upstream weights (including first
            # dwell approximation, not exact departure-to-arrival).
            note = "symmetric published segment proxy; dwell unspecified" if incheon else "directional segment + 30s dwell proxy"
            for x,y in ([(a,b),(b,a)] if incheon else [(a,b)]):
                apply(x,y,v if incheon else v+30,"RIDE",source,file,i,note,{"ESTIMATED"})

    # Operator official Seoul Metro segment times: source row describes the
    # previous station -> this station. No inferred missing links, no
    # replacement of newer timetable edges. Unknown dwell is an estimate.
    file = "seoul-metro-interstation-time-distance-20240810.cp949.csv"
    data = rows(RAW / file,"cp949")
    for prev,r in zip(data,data[1:]):
        v=secs(r["소요시간"])
        if prev["호선"] != r["호선"] or not v or float(r["역간거리(km)"] or 0)<=0:
            continue
        a,b=find(r["호선"],prev["역명"]),find(r["호선"],r["역명"])
        for x,y in [(a,b),(b,a)]:
            apply(x,y,v,"RIDE","OPERATOR_ESTIMATED",file,r["연번"],
                  "published previous-segment proxy, symmetric; dwell unspecified",{"ESTIMATED"})

    # Distances with explicit row-order interpretation verified from headers,
    # end-station blanks, and (where available) next/previous agreement.
    # Distance / same upstream commercial speed (dwell already included).
    for file,line,has_reverse in [
        ("arex-interstation-distance-20260630.cp949.csv","인천국제공항선",True),
        ("gyeongui-jungang-interstation-distance-20260630.cp949.csv","경의·중앙선",False),
        ("gyeonggang-interstation-distance-20260630.cp949.csv","경강선",False),
        ("suin-bundang-interstation-distance-20260630.cp949.csv","수인분당선",True)]:
        data=rows(RAW / file,"cp949")
        for i,(r,n) in enumerate(zip(data,data[1:]),1):
            km=r.get("역간거리",r.get("역간거리(km)",""))
            try:
                d=float(km)
                if not math.isfinite(d) or d<=0 or (has_reverse and d!=float(n["후행역간거리"])):
                    continue
            except (ValueError,TypeError):
                continue
            a,b=find(line,r["역명"]),find(line,n["역명"])
            for x,y in [(a,b),(b,a)]:
                apply(x,y,round(d*3600/SPEED[line]),"RIDE","DISTANCE_ESTIMATED",file,i,
                      f"official distance {d}km / baseline commercial speed {SPEED[line]}km/h",{"ESTIMATED"})

    # Current official transfer walk values. Reuse upstream target-line
    # headway and 180s penalty. Exact direction preferred; reverse only
    # when missing, as an explicitly symmetric walking assumption.
    file="seoul-metro-transfer-distance-official-20260831.csv"
    walk={}
    for r in rows(RAW / file):
        f,t=r["호선"],LINE.get(r["환승노선"],r["환승노선"])
        a,b=find(f,r["환승역명"]),find(t,r["환승역명"])
        v=secs(r["환승소요시간"])
        if not a or not b or a==b or not v: continue
        key=(a,b)
        if key in walk and walk[key][0]!=v:
            raise ValueError("conflicting official transfer values")
        walk[key]=(v,r["연번"])
    for a,b in sorted(set(walk)|{(b,a) for a,b in walk}):
        v,i=walk.get((a,b),walk.get((b,a)))
        # Restrict to prior estimated/GTX edges; preserve already sourced
        # timetable, shared and manually modeled transfers.
        e=by_pair.get((a,b))
        if not e or e["edge_type"]!="TRANSFER" or e["source"] not in {"ESTIMATED","GTX"}:continue
        wait=HEADWAY.get(by_id[b]["line_key"],5)*30
        apply(a,b,v+wait+180,"TRANSFER","WALK_ESTIMATED",file,i,
              "official walk + baseline half-headway + 180s; "+("direct" if (a,b) in walk else "reverse proxy"),{"ESTIMATED","GTX"})

    # All IDs, topology, target identity and baseline connectivity preserved.
    if len(by_id)!=len(nodes) or len(by_pair)!=len(edges) or len(nodes)!=meta["rows"] or len(edges)!=meta["graph"]["edges"]:
        raise ValueError("topology/count mismatch")
    for e in edges:
        if e["from_node_id"] not in by_id or e["to_node_id"] not in by_id or int(e["seconds"])<=0:
            raise ValueError("invalid edge")
    edge_out=csv_bytes(edges,list(edges[0]))
    audit_out=csv_bytes(audit,list(audit[0]))
    meta.update(dataset_id="kr-seoul-enriched-20261205",region="kr-seoul",
                acquired_date=DAY,cost_profile="subway_etl_v1",
                status="experimental_static_enriched_graph",
                license="Baseline KOGL Type 1; public data catalog unrestricted; operator numeric evidence with attribution, individual terms unconfirmed.",
                enrichment={"source_manifest":"data/transit/official-source-evidence-manifest.json",
                            "audit":"data/transit/kr-seoul/evidence/graph-enrichment-audit.csv",
                            "updated_edges":len(audit),"counts":dict(Counter(r["new_source"] for r in audit)),
                            "skipped_attempts":dict(skipped),
                            "sources":sorted({r["evidence"] for r in audit}),
                            "costs":"representative static estimates; not actual/live travel times"})
    meta["graph"].update(snapshot_git_blob_sha1=blob(edge_out),status="experimental_enriched",
                        cost_basis="same baseline arrival-to-arrival and transfer penalty profile; new evidence estimates")
    meta["attribution"]+=" Enrichment: Incheon Transit Corporation, Shinbundang operator, Seoul Metro, National Railroad Authority via data.go.kr and data.seoul.go.kr; per-edge source in audit."
    outputs={"assets/kr-seoul-station_nodes.csv":node_bytes,
             "assets/kr-seoul-station_edges.csv":edge_out,
             "assets/kr-seoul-transit-metadata.json":(json.dumps(meta,ensure_ascii=False,indent=2)+"\n").encode()}
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    for name,b in outputs.items():
        manifest["files"][name]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
    manifest["files"] = dict(sorted(manifest["files"].items()))
    return {**{ROOT/"skills/meetpoint"/k:v for k,v in outputs.items()},
            AUDIT:audit_out,MANIFEST:(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n").encode()},meta

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    files,meta=build()
    for path,b in files.items():
        if args.check:
            if path.read_bytes()!=b:raise SystemExit("not reproducible: "+str(path))
        else:path.write_bytes(b)
    print(json.dumps(meta["enrichment"],ensure_ascii=False))
