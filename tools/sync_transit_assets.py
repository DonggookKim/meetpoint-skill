"""Promote the pinned staging snapshot into installable Skill assets, byte exact."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/transit/kr-seoul"
ASSETS = ROOT / "skills/meetpoint/assets"


def sync():
    metadata = json.loads((SOURCE / "metadata.json").read_text(encoding="utf-8"))
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name in ("station_nodes.csv", "station_edges.csv"):
        shutil.copyfile(SOURCE / name, ASSETS / ("seoul-" + name))
    metadata["runtime_enabled"] = True
    metadata["status"] = "experimental_graph_cost_only"
    metadata["graph"]["runtime_enabled"] = True
    metadata["attribution"] = (
        "Derived by minseok852/subway-etl from public data released under KOGL Type 1 "
        "by Seoul Metro and Korean public authorities: urban railway station and line "
        "standard data, train timetables, interstation times/distances, and transfer "
        "times/distances. Sources: https://www.data.go.kr and https://data.seoul.go.kr. "
        "Some GTX-A coordinates use Wikidata (CC0) or operator data; see upstream "
        "etl/manual_edges.py. Data is not represented as a current official timetable."
    )
    metadata["license_url"] = (
        "https://github.com/minseok852/subway-etl/blob/"
        + metadata["upstream_commit"] + "/LICENSE"
    )
    (ASSETS / "seoul-transit-metadata.json").write_bytes(
        (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    )


if __name__ == "__main__":
    sync()
