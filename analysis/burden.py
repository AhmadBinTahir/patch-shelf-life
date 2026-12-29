"""Exploratory: replay 2026 for a user who upgrades on every alert that covers the installed version.

The user starts on 1 January with the newest stable release and then follows one policy.
usage: burden.py {pypi|npm} OSV_ZIP RELEASES_JSON OUT_JSON
"""
import json, sys
from collections import Counter
from datetime import date

import numpy as np

from analyze import load_all

START = date(2026, 1, 1)


def replay(advs, rel, end, policy, start=START):
    """Return (forced upgrades, days installed version was covered by a published advisory)."""
    have = [v for v, d in rel if d <= start and not v.is_prerelease]
    if not have:
        return None
    cur, ups, exposed = max(have), 0, 0
    days = sorted({a.day for a in advs if start < a.day <= end} | {d for _, d in rel if start < d <= end} | {start})
    for i, today in enumerate(days):
        known = [a for a in advs if a.day <= today]
        if any(a.covers(cur) for a in known):
            ok = sorted(v for v, d in rel if d <= today and not v.is_prerelease and v > cur and not any(a.covers(v) for a in known))
            if ok:
                cur, ups = (ok[0] if policy == "min" else ok[-1]), ups + 1
            else:
                exposed += ((days[i + 1] if i + 1 < len(days) else end) - today).days
    return ups, exposed


if __name__ == "__main__":
    eco, zip_path, rel_path, out = sys.argv[1:5]
    advs, rel, end, _, _ = load_all(eco, zip_path, rel_path)
    A, B = [], []
    for p, l in advs.items():
        if rel.get(p) and any(START < a.day <= end for a in l):
            r = sorted(rel[p])
            a, b = replay(l, r, end, "min"), replay(l, r, end, "latest")
            if a and a[0]:
                A.append(a[0]); B.append(b[0])
    A, B = np.array(A), np.array(B)
    rng = np.random.default_rng(1)
    bs = [1 - B[i].sum() / A[i].sum() for i in (rng.integers(0, len(A), len(A)) for _ in range(1000))]
    res = {"packages": len(A), "upgrades_min": int(A.sum()), "upgrades_latest": int(B.sum()),
           "saved": {"est": round(float(1 - B.sum() / A.sum()), 4), "ci": [round(float(x), 4) for x in np.percentile(bs, [2.5, 97.5])]},
           "repeat_min": int((A - 1).sum()), "repeat_saved": round(float((A - B).sum() / (A - 1).sum()), 4), "one_only": int((A == 1).sum()), "five_or_more": int((A >= 5).sum()), "max": int(A.max()),
           "share_from_five_or_more": round(float(A[A >= 5].sum() / A.sum()), 4), "fewer": int((B < A).sum()), "more": int((B > A).sum())}
    json.dump(res, open(out, "w", newline="\n"), indent=1)
    print(res)
