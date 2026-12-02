import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent/"src"))
from probe import run_probe, PATHS

p = argparse.ArgumentParser()
p.add_argument("--stage", choices=PATHS+("all",), default="all")
p.add_argument("--weight", choices=("adjusted","raw"), default="adjusted")
p.add_argument("--repeat", type=int, default=1)
a = p.parse_args()
if not 1 <= a.repeat <= 30: p.error("repeat must be 1..30")
results = [run_probe(s, a.weight) for _ in range(a.repeat)
           for s in (PATHS if a.stage=="all" else (a.stage,))]
print(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False))
sys.exit(0 if all(r["status"]=="ok" for r in results) else 1)
