"""Exploratory checks added after an independent review of the first draft.

usage: revision.py {pypi|npm} OSV_ZIP RELEASES_JSON OUT_JSON
"""
import json, sys
from collections import Counter

import numpy as np

from analyze import ci, difference, estimate, first, group_difference, load_all, outcome, select
from core import km_curves, shelf

eco, zip_path, rel_path, out = sys.argv[1:5]
advs, rel, end, F0, _ = load_all(eco, zip_path, rel_path)
timely, C = select(F0)
R = {}
# Alert days that never became a fix event
c = Counter()
for p, l in advs.items():
    for d in {a.day for a in l if a.day < end}:
        batch = [a for a in l if a.day == d]
        c["alert_days"] += 1
        c["no_release_dates" if not rel.get(p) else "no_fix_announced" if not any(k == "fixed" for a in batch for *_, k in a.intervals) else "other"] += 1
c["no_suitable_release"] = c.pop("other") - len(F0)
R["flow"] = dict(c)
# 2026 by quarter, and against 2023-2025
old = [f for f in C if 2023 <= f.day.year <= 2025]
Q = {q: [f for f in C if f.day.year == 2026 and (f.day.month - 1) // 3 + 1 == q] for q in range(1, 5)}
R["quarters"] = {f"q{q}": estimate(v, "end_min") for q, v in Q.items()}
R["h1_vs_old"], R["h2_vs_old"], R["q4_vs_old"] = (group_difference(x, old, "end_min") for x in (Q[1] + Q[2], Q[3] + Q[4], Q[4]))
R["advisories_by_year"] = dict(sorted(Counter(a.day.year for a in {a.id: a for l in advs.values() for a in l}.values()).items()))
# One year without extrapolating over censored alerts
full = [f for f in C if (end - f.day).days >= 365]
R["fully_followed"] = {"events": len(full), "share": round(float(np.mean([f.end_min[1] and f.end_min[0] <= 365 for f in full])), 4)}
# Three policies on one set of events
X = [f for f in C if f.minimum != f.latest and not f.dirty_lat]
R["same_events"] = {"min": estimate(X, "end_min"), "major": estimate(X, "end_major"), "latest": estimate(X, "end_lat"), "min_minus_major": difference(X, "end_min", "end_major")}
# Fixes already covered on the first day counted as ended on day 0
t = np.array([0 if f.dirty_min else f.end_min[0] for f in timely]); o = np.array([f.dirty_min or f.end_min[1] for f in timely], float)
R["day_zero_included_d90"] = round(float(km_curves(t, o, np.ones(len(t)), np.array([90]))[0]), 4)
# Weakness types: the next advisory against a random other advisory of the same package
by = {(p, a.id): a for p, l in advs.items() for a in l}
hit, base, who = [], [], []
for f in C:
    if f.end_min[1]:
        skip = {*f.ids, *f.end_min[2]}
        others = [a for a in advs[f.package] if a.id not in skip]
        if others:
            mine = frozenset().union(*(by[f.package, i].cwes for i in f.ids))
            nxt = [by[f.package, i] for i in f.end_min[2]]
            hit.append(np.mean([bool(mine & a.cwes) for a in nxt])); base.append(np.mean([bool(mine & a.cwes) for a in others])); who.append(f)
hit, base = np.array(hit), np.array(base)
from analyze import draws
bs = [((hit - base) * m).sum() / m.sum() for m in draws(who)]
R["cwe_same_package"] = {"events": len(hit), "next": round(float(hit.mean()), 4), "other": round(float(base.mean()), 4), "gap": {"est": round(float((hit - base).mean()), 4), "ci": ci(bs)}}
# Lowest patched branch instead of the highest
low = []
for f in C:
    batch = [by[f.package, i] for i in f.ids]
    known = [a for a in advs[f.package] if a.day <= f.day]
    los = [hi for a in batch for _, hi, k in a.intervals if k == "fixed"]
    ok = sorted(v for v, d in rel[f.package] if d <= f.day and not v.is_prerelease and v >= min(los) and not any(a.covers(v) for a in batch))
    if ok and ok[0] != f.minimum and not any(a.covers(ok[0]) for a in known):
        f.end_low = shelf(ok[0], f.day, advs[f.package], end); low.append(f)
R["lowest_branch"] = {"low": estimate(low, "end_low"), "main": estimate(low, "end_min")}
# Simple rule: three or more advisories in the previous year
K = [f for f in C if f.day.year >= 2021 and (end - f.day).days >= 90]
flag, lost = np.array([f.prior >= 3 for f in K]), np.array([f.end_min[1] and f.end_min[0] <= 90 for f in K])
R["rule"] = {"events": len(K), "flagged": round(float(flag.mean()), 4), "caught": round(float(lost[flag].sum() / lost.sum()), 4), "precision": round(float(lost[flag].mean()), 4)}
# One event per identical advisory set and day, whatever the package name
R["one_per_shared_advisory"] = estimate(list({(f.ids, f.day): f for f in C}.values()), "end_min")
R["prior_all_years"] = group_difference([f for f in C if f.prior >= 3], [f for f in C if f.prior == 0], "end_min")
json.dump(R, open(out, "w", newline="\n"), indent=1)
