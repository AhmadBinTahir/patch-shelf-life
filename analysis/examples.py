"""Alert days in 2026 of the popular packages with the most of them (same popularity rule as analyze.py).

usage: examples.py {pypi|npm} OSV_ZIP RELEASES_JSON POPULAR_JSON OUT_JSON
"""
import json, sys
from collections import defaultdict

from packaging.utils import canonicalize_name

from analyze import load_all, select

eco, zip_path, rel_path, pop_path, out = sys.argv[1:6]
*_, F, _ = load_all(eco, zip_path, rel_path)
pop = json.load(open(pop_path, encoding="utf8"))
popular = {canonicalize_name(r["project"]) for r in pop["rows"][:5000]} if eco == "pypi" else {p for p, n in pop.items() if n and n >= 1_000_000}
g = defaultdict(list)
for f in select(F)[1]:
    if f.day.year == 2026 and f.package in popular:
        g[f.package].append(f)
top = sorted(g.items(), key=lambda x: (-len(x[1]), x[0]))[:5]
json.dump([{"package": p, "days": [str(f.day) for f in v], "first": str(v[0].minimum), "last": str(v[-1].minimum)} for p, v in top],
          open(out, "w", newline="\n"), indent=1)
print([(p, len(v)) for p, v in top])
