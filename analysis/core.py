"""Build fix events from OSV records and measure how long each recommended version stays clean.

A fix event is one (package, alert day). On that day a user is told to upgrade.
  minimum policy: the lowest release that is outside every range announced that day
                  on the newest fixed branch (what Dependabot security updates aim for)
  major policy:   the newest stable release with the same major number as the minimum
  latest policy:  the newest stable release that existed at the end of that day
The shelf life ends on the first later day on which an advisory covering the chosen version is alerted.
"""
import bisect
import json
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import numpy as np
from packaging.version import InvalidVersion, Version


@dataclass(frozen=True)
class Advisory:
    id: str
    day: date
    published: date
    intervals: tuple
    cwes: frozenset
    severity: str
    text: str
    aliases: frozenset

    def covers(self, v):
        for lo, hi, kind in self.intervals:
            if v >= lo and (kind == "open" or (v < hi if kind == "fixed" else v <= hi)):
                return True
        return False


def intervals(ranges, versions, parse):
    out = []
    for r in ranges:
        if r["type"] == "GIT":
            continue
        lo = None
        for e in r["events"]:
            if "introduced" in e:
                lo = parse(e["introduced"])
            elif "fixed" in e and lo is not None:
                out.append((lo, parse(e["fixed"]), "fixed"))
                lo = None
            elif "last_affected" in e and lo is not None:
                out.append((lo, parse(e["last_affected"]), "last"))
                lo = None
        if lo is not None:
            out.append((lo, None, "open"))
    if not ranges:
        out = [(parse(v), parse(v), "last") for v in versions]
    return tuple(out)


def day(s):
    return date.fromisoformat(s[:10])


def load(zip_path, ecosystem, parse, norm, clock="alert"):
    """Return {package: [Advisory, ...]} for reviewed, non-withdrawn GHSA records."""
    out, dropped = defaultdict(list), 0
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            if not n.startswith("GHSA"):
                continue
            r = json.loads(z.read(n))
            if r.get("withdrawn"):
                continue
            db = r.get("database_specific", {})
            pub = day(r["published"])
            rev = day(db.get("github_reviewed_at") or r["published"])
            per = defaultdict(list)
            for a in r.get("affected", []):
                if a["package"]["ecosystem"] == ecosystem:
                    per[norm(a["package"]["name"])].append(a)
            for p, items in per.items():
                try:
                    iv = tuple(x for a in items for x in intervals(a.get("ranges", []), a.get("versions", []), parse))
                except (InvalidVersion, ValueError):
                    dropped += 1
                    continue
                out[p].append(Advisory(r["id"], max(pub, rev) if clock == "alert" else pub, pub, iv,
                                       frozenset(db.get("cwe_ids") or ()), db.get("severity") or "",
                                       r.get("summary", "") + "\n" + r.get("details", ""), frozenset(r.get("aliases", []))))
    for l in out.values():
        l.sort(key=lambda a: (a.day, a.id))
    return dict(out), dropped


@dataclass
class Fix:
    package: str
    day: date
    ids: tuple
    minimum: object
    latest: object
    min_released: date
    lat_released: date
    dirty_min: bool   # already covered by an advisory alerted on or before this day
    dirty_lat: bool
    end_min: tuple    # (days, observed, advisory ids that ended it)
    end_lat: tuple
    prior: int        # advisories for the package in the 365 days before this day
    major: object
    end_major: tuple
    dirty_major: bool
    severe_min: tuple  # same as end_min, counting only high and critical advisories
    severe_lat: tuple
    severe_batch: bool


def shelf(v, today, advs, end):
    for i, a in enumerate(advs):
        if a.day > today and a.covers(v):
            return ((a.day - today).days, True, tuple(b.id for b in advs[i:] if b.day == a.day and b.covers(v)))
    return ((end - today).days, False, ())


def fixes(advs_by_pkg, releases, end):
    """releases: {package: [(Version, first upload date), ...]} without yanked or unparsable releases."""
    out = []
    for p, advs in advs_by_pkg.items():
        rel = releases.get(p)
        if not rel:
            continue
        rel = sorted(rel)
        for today in sorted({a.day for a in advs}):
            if today >= end:
                continue
            batch = [a for a in advs if a.day == today]
            his = [hi for a in batch for _, hi, k in a.intervals if k == "fixed"]
            if not his:
                continue
            floor = max(his)
            have = [(v, d) for v, d in rel if d <= today and not v.is_prerelease]
            ok = [(v, d) for v, d in have if v >= floor and not any(a.covers(v) for a in batch)]
            if not ok:
                continue
            (mv, md), (lv, ld) = ok[0], have[-1]
            jv = [v for v, _ in have if v.major == mv.major][-1]
            known = [a for a in advs if a.day <= today]
            severe = [a for a in advs if a.severity in ("HIGH", "CRITICAL")]
            out.append(Fix(p, today, tuple(a.id for a in batch), mv, lv, md, ld,
                           any(a.covers(mv) for a in known), any(a.covers(lv) for a in known),
                           shelf(mv, today, advs, end), shelf(lv, today, advs, end),
                           sum(0 < (today - a.day).days <= 365 for a in advs),
                           jv, shelf(jv, today, advs, end), any(a.covers(jv) for a in known),
                           shelf(mv, today, severe, end), shelf(lv, today, severe, end),
                           any(a in severe for a in batch)))
    return out


def km(rows, at):
    """Kaplan-Meier estimate of the share ended by day `at`; rows are (days, observed)."""
    times = sorted(t for t, _ in rows)
    ev = defaultdict(int)
    for t, o in rows:
        if o:
            ev[t] += 1
    s = 1.0
    for t in sorted(ev):
        if t > at:
            break
        s *= 1 - ev[t] / (len(times) - bisect.bisect_left(times, t))
    return 1 - s


def km_curves(day, observed, weight, grid):
    """Weighted Kaplan-Meier share ended by each day in `grid`."""
    order = np.argsort(day, kind="stable")
    d, w = day[order], weight[order]
    at_risk = np.cumsum(w[::-1])[::-1]
    u, first = np.unique(d, return_index=True)
    ended = np.add.reduceat(w * observed[order], first)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(at_risk[first] > 0, ended / at_risk[first], 0)
    s = np.cumprod(1 - h)
    i = np.searchsorted(u, grid, side="right") - 1
    return np.where(i >= 0, 1 - s[np.maximum(i, 0)], 0.0)
