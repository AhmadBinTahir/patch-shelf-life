"""Compare our version matching with the public OSV query service on a random sample.

usage: crosscheck.py {pypi|npm} OSV_ZIP RELEASES_JSON OUT_JSON
"""
import json, random, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

from analyze import load_all, select

eco, zip_path, rel_path, out = sys.argv[1:5]
advs, rel, end, F, _ = load_all(eco, zip_path, rel_path)
sample = random.Random(20261229).sample(select(F)[1], 300)


def ask(f):
    found, token = set(), None
    while True:
        q = {"version": str(f.minimum), "package": {"name": f.package, "ecosystem": {"pypi": "PyPI", "npm": "npm"}[eco]}}
        if token:
            q["page_token"] = token
        for _ in range(4):
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request("https://api.osv.dev/v1/query", json.dumps(q).encode(),
                              {"Content-Type": "application/json", "User-Agent": "patch-shelf-life-study"}), timeout=40))
                break
            except Exception:
                time.sleep(2)
        else:
            return None
        found |= {v["id"] for v in r.get("vulns", []) if v["id"].startswith("GHSA") and not v.get("withdrawn") and v["published"][:10] <= str(end)}
        token = r.get("next_page_token")
        if not token:
            return found


with ThreadPoolExecutor(6) as ex:
    theirs = list(ex.map(ask, sample))
known = {p: {a.id for a in l} for p, l in advs.items()}
same, diff, pairs = 0, [], [0, 0, 0]
for f, t in zip(sample, theirs):
    if t is None:
        continue
    ours = {a.id for a in advs[f.package] if a.covers(f.minimum)}
    t &= known[f.package]
    pairs[0] += len(ours & t); pairs[1] += len(ours - t); pairs[2] += len(t - ours)
    if ours == t:
        same += 1
    else:
        diff.append([f.package, str(f.minimum), sorted(ours - t), sorted(t - ours)])
res = {"sampled": len(sample), "answered": sum(t is not None for t in theirs), "identical": same,
       "advisory_matches_both": pairs[0], "only_ours": pairs[1], "only_osv": pairs[2]}
json.dump(res, open(out, "w", newline="\n"), indent=1)
print(res); print(*diff[:12], sep="\n")
