"""Run the pre-specified analysis for one ecosystem and write aggregate results.

usage: analyze.py {pypi|npm} OSV_ZIP RELEASES_JSON POPULAR_JSON OUT_JSON [TOPICS_JSON]
"""
import json, sys
from collections import Counter
from datetime import datetime

import numpy as np
from packaging.utils import canonicalize_name
from packaging.version import Version

from core import fixes, km_curves, load

GRID = np.array([30, 90, 180, 365])
FULL = np.arange(0, 731, 5)
B = 1000


def day(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00")).date()


def arr(F, field):
    e = [getattr(f, field) for f in F]
    return (np.array([x[0] for x in e]), np.array([x[1] for x in e], float), np.ones(len(F)))


def draws(F, seed=1):
    """Bootstrap multiplicities per row, resampling whole packages."""
    names = sorted({f.package for f in F})
    ix = {p: i for i, p in enumerate(names)}
    row = np.array([ix[f.package] for f in F])
    rng = np.random.default_rng(seed)
    for _ in range(B):
        yield np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names))[row]


def ci(x):
    return [round(float(v), 4) for v in np.nanpercentile(np.array(x), [2.5, 97.5])]


def first(F):
    """The earliest event of each package: one per package, chosen without looking at what followed."""
    seen = {}
    for f in sorted(F, key=lambda f: f.day):
        seen.setdefault(f.package, f)
    return list(seen.values())


def estimate(F, field, boot=True):
    t, o, w = arr(F, field)
    est = km_curves(t, o, w, GRID)
    out = {"events": len(F), "packages": len({f.package for f in F}), "ended": int(o.sum())}
    bs = np.array([km_curves(t, o, w * m, GRID) for m in draws(F)]) if boot else None
    for i, g in enumerate(GRID):
        out[f"d{g}"] = {"est": round(float(est[i]), 4), **({"ci": ci(bs[:, i])} if boot else {})}
    return out


def difference(F, a, b):
    """Paired difference a - b in share ended, same bootstrap draw for both."""
    A, Bb = arr(F, a), arr(F, b)
    est = km_curves(*A, GRID) - km_curves(*Bb, GRID)
    bs = np.array([km_curves(A[0], A[1], A[2] * m, GRID) - km_curves(Bb[0], Bb[1], Bb[2] * m, GRID) for m in draws(F)])
    return {f"d{g}": {"est": round(float(est[i]), 4), "ci": ci(bs[:, i])} for i, g in enumerate(GRID)}


def group_difference(F1, F0, field):
    a, b = arr(F1, field), arr(F0, field)
    est = km_curves(*a, GRID) - km_curves(*b, GRID)
    U = F1 + F0
    k = len(F1)
    bs = [km_curves(a[0], a[1], a[2] * m[:k], GRID) - km_curves(b[0], b[1], b[2] * m[k:], GRID) for m in draws(U)]
    return {f"d{g}": {"est": round(float(est[i]), 4), "ci": ci(np.array(bs)[:, i])} for i, g in enumerate(GRID)}


def curve(F, field):
    return [round(float(x), 4) for x in km_curves(*arr(F, field), FULL)]


def outcome(F, a, b):
    c = Counter()
    for f in F:
        x, y = getattr(f, a), getattr(f, b)
        if not x[1] and not y[1]:
            c["neither ended"] += 1
        elif x[1] and y[1] and x[0] == y[0]:
            c["same day"] += 1
        elif y[0] > x[0]:
            c["second lasted longer"] += 1
        else:
            c["first lasted longer"] += 1
    return dict(c)


def load_all(eco, zip_path, rel_path, clock="alert"):
    if eco == "pypi":
        advs, dropped = load(zip_path, "PyPI", Version, canonicalize_name, clock)
        parse = Version
    else:
        from npmver import NpmVersion as parse
        advs, dropped = load(zip_path, "npm", parse, str, clock)
    rel = {}
    for p, d in json.load(open(rel_path, encoding="utf8")).items():
        if isinstance(d, dict):
            r = []
            for v, (t, gone) in d.items():
                if not gone:
                    try:
                        r.append((parse(v), day(t)))
                    except ValueError:
                        pass
            rel[p] = r
    end = max(a.day for l in advs.values() for a in l)
    F = fixes(advs, rel, end)
    return advs, rel, end, F, dropped


PRIOR = [("0", 0, 0), ("1-2", 1, 2), ("3-9", 3, 9), ("10+", 10, 10**6)]


def select(F):
    timely = [f for f in F if (f.day - f.min_released).days <= 365]
    return timely, [f for f in timely if not f.dirty_min]


def main():
    eco, zip_path, rel_path, pop_path, out_path = sys.argv[1:6]
    advs, rel, end, F0, dropped = load_all(eco, zip_path, rel_path)
    timely, C = select(F0)
    R = {"ecosystem": eco, "last_day": str(end),
         "flow": {"advisories": len({a.id for l in advs.values() for a in l}), "packages_with_advisories": len(advs),
                  "package_records_dropped_unparsable": dropped, "packages_with_release_dates": sum(bool(rel.get(p)) for p in advs),
                  "fix_events": len(F0), "timely": len(timely), "covered_on_day_one_min": sum(f.dirty_min for f in timely),
                  "covered_on_day_one_latest": sum(f.dirty_lat for f in timely), "analysed": len(C),
                  "analysed_packages": len({f.package for f in C})}}
    R["min"] = estimate(C, "end_min")
    R["min_first_per_package"] = estimate(first(C), "end_min")
    R["latest"] = estimate([f for f in C if not f.dirty_lat], "end_lat")
    R["severe_min"] = estimate(C, "severe_min")
    R["by_year"] = {y: {"event": estimate(Y, "end_min"), "first_per_package": estimate(first(Y), "end_min")}
                    for y in range(2020, 2027) if (Y := [f for f in C if f.day.year == y])}
    new, old = [f for f in C if f.day.year == 2026], [f for f in C if 2023 <= f.day.year <= 2025]
    R["y2026_vs_2023_25"] = {"event": group_difference(new, old, "end_min"), "first_per_package": group_difference(first(new), first(old), "end_min")}
    X = [f for f in C if f.minimum != f.latest and not f.dirty_lat]
    R["policy"] = {"share_where_policies_differ": round(len(X) / len(C), 4), "min": estimate(X, "end_min"), "latest": estimate(X, "end_lat"),
                   "min_minus_latest": difference(X, "end_min", "end_lat"), "outcome": outcome(X, "end_min", "end_lat"),
                   "severe_min_minus_latest": difference(X, "severe_min", "severe_lat")}
    M = [f for f in C if f.minimum != f.major and not f.dirty_major]
    R["policy_same_major"] = {"min_minus_major": difference(M, "end_min", "end_major"), "outcome": outcome(M, "end_min", "end_major"), "events": len(M)}
    P = {k: [f for f in C if lo <= f.prior <= hi and f.day.year >= 2021] for k, lo, hi in PRIOR}
    R["prior"] = {k: estimate(v, "end_min") for k, v in P.items() if v}
    R["prior_first_per_package"] = {k: estimate(first(v), "end_min") for k, v in P.items() if v}
    R["prior_3plus_minus_0"] = group_difference(P["3-9"] + P["10+"], P["0"], "end_min")
    # Links between an ended fix and the advisory that ended it
    by_id = {(p, a.id): a for p, l in advs.items() for a in l}
    link = Counter()
    for f in C:
        if f.end_min[1]:
            link["ended"] += 1
            fixed = [by_id[f.package, i] for i in f.ids]
            names = {i.lower() for a in fixed for i in {a.id, *a.aliases} if i.startswith(("GHSA", "CVE"))}
            nxt = [by_id[f.package, i] for i in f.end_min[2]]
            text = " ".join(a.text for a in nxt).lower()
            link["cites_earlier"] += any(i in text for i in names)
            link["same_cwe"] += bool(frozenset().union(*(a.cwes for a in fixed)) & frozenset().union(*(a.cwes for a in nxt)))
            link["next_has_no_fix"] += all(not any(k == "fixed" for *_, k in a.intervals) for a in nxt)
    R["next_advisory"] = dict(link)
    top = Counter(f.package for f in C).most_common(10)
    names = {p for p, _ in top}
    R["concentration"] = {"events_in_top_10_packages": sum(n for _, n in top)}
    pop = json.load(open(pop_path, encoding="utf8"))
    popular = {canonicalize_name(r["project"]) for r in pop["rows"][:5000]} if eco == "pypi" else {p for p, n in pop.items() if n and n >= 1_000_000}
    *_, F_pub, _ = load_all(eco, zip_path, rel_path, "published")
    R["robustness"] = {
        "without_top_10_packages": estimate([f for f in C if f.package not in names], "end_min"),
        "popular_packages": estimate([f for f in C if f.package in popular], "end_min"),
        "published_date_clock": estimate(select(F_pub)[1], "end_min"),
        "all_fix_ages": estimate([f for f in F0 if not f.dirty_min], "end_min")}
    if len(sys.argv) > 6:
        topic = json.load(open(sys.argv[6], encoding="utf8"))
        K = [f for f in C if f.day.year >= 2023 and topic.get(f.package)]
        ai, no = [f for f in K if topic[f.package]["ai"]], [f for f in K if not topic[f.package]["ai"]]
        R["ai_topic"] = {"ai": estimate(ai, "end_min"), "other": estimate(no, "end_min"), "ai_first": estimate(first(ai), "end_min"),
                         "other_first": estimate(first(no), "end_min"), "difference_first": group_difference(first(ai), first(no), "end_min")}
    R["curves"] = {"grid": FULL.tolist(), "min": curve(X, "end_min"), "latest": curve(X, "end_lat"), "all_min": curve(C, "end_min"),
                   "prior": {k: curve(v, "end_min") for k, v in P.items() if v}}
    json.dump(R, open(out_path, "w", newline="\n"), indent=1)


if __name__ == "__main__":
    main()
