"""Exploratory checks added after the npm result was known.

usage: extra.py {pypi|npm} OSV_ZIP RELEASES_JSON POPULAR_JSON OUT_JSON
"""
import json, sys

import numpy as np
from packaging.utils import canonicalize_name

from analyze import FULL, PRIOR, curve, draws, estimate, load_all, select

eco, zip_path, rel_path, pop_path, out = sys.argv[1:6]
advs, rel, end, F0, _ = load_all(eco, zip_path, rel_path)
C = select(F0)[1]
pop = json.load(open(pop_path, encoding="utf8"))
popular = {canonicalize_name(r["project"]) for r in pop["rows"][:5000]} if eco == "pypi" else {p for p, n in pop.items() if n and n >= 1_000_000}
R = {}
R["history_by_period"] = {name: {k: estimate(v, "end_min") for k, lo, hi in PRIOR if len(v := [f for f in C if a <= f.day.year <= b and lo <= f.prior <= hi]) >= 20}
                          for name, a, b in (("2021-2025", 2021, 2025), ("2026", 2026, 2026))}
R["history_popular"] = {k: estimate(v, "end_min") for k, lo, hi in PRIOR if (v := [f for f in C if f.day.year >= 2021 and f.package in popular and lo <= f.prior <= hi])}
G = {k: [f for f in C if f.day.year >= 2021 and lo <= f.prior <= hi] for k, lo, hi in PRIOR}
half = {}
for k, v in G.items():
    from core import km_curves
    t = np.array([f.end_min[0] for f in v]); o = np.array([f.end_min[1] for f in v], float); grid = np.arange(0, 1500)
    y = km_curves(t, o, np.ones(len(v)), grid)
    half[k] = int(np.argmax(y >= .5)) if (y >= .5).any() else None
R["median_days"] = half
ended = [f for f in C if f.end_min[1]]
R["ended_within_7_days"] = {"ended": len(ended), "within_7": sum(f.end_min[0] <= 7 for f in ended)}
# Same weakness type: observed against a random other package's next advisory
by = {(p, a.id): a for p, l in advs.items() for a in l}
first = [frozenset().union(*(by[f.package, i].cwes for i in f.ids)) for f in ended]
nxt = [frozenset().union(*(by[f.package, i].cwes for i in f.end_min[2])) for f in ended]
rng = np.random.default_rng(1)
chance = [np.mean([bool(a & nxt[j]) for a, j in zip(first, rng.permutation(len(nxt)))]) for _ in range(200)]
R["same_cwe"] = {"observed": round(float(np.mean([bool(a & b) for a, b in zip(first, nxt)])), 4), "chance": round(float(np.mean(chance)), 4)}
obs = np.array([bool(a & b) for a, b in zip(first, nxt)], float)
bs = [(obs * m).sum() / m.sum() for m in draws(ended)]
R["same_cwe"]["ci"] = [round(float(x), 4) for x in np.percentile(bs, [2.5, 97.5])]
X = [f for f in C if f.minimum != f.latest and not f.dirty_lat and f.end_min[1]]
R["h3"] = {"minimum_ended": len(X), "latest_same_day_or_earlier": sum(f.end_lat[1] and f.end_lat[0] <= f.end_min[0] for f in X)}
json.dump(R, open(out, "w", newline="\n"), indent=1)
