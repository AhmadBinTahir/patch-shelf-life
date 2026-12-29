"""Fetch publish times of every available version, and last-month downloads, for npm packages with an advisory."""
import gzip, json, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def get(url):
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": "patch-shelf-life-study"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(10 * (attempt + 1) if e.code == 429 else 1)
        except Exception:
            time.sleep(1)
    return "error"


def releases(p):
    d = get("https://registry.npmjs.org/" + urllib.parse.quote(p, safe="@"))
    if not isinstance(d, dict):
        return p, d
    have = d.get("versions") or {}
    return p, {v: [t, False] for v, t in (d.get("time") or {}).items() if v in have}


def packages(path):
    out = set()
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.startswith("GHSA"):
                r = json.loads(z.read(n))
                if not r.get("withdrawn"):
                    out |= {a["package"]["name"] for a in r.get("affected", []) if a["package"]["ecosystem"] == "npm"}
    return sorted(out)


if __name__ == "__main__":
    src, rel, pop = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    names = packages(src)
    got = json.loads(rel.read_text(encoding="utf8")) if rel.exists() else {}
    todo = [p for p in names if got.get(p, "error") == "error"]
    with ThreadPoolExecutor(6) as ex:
        for i in range(0, len(todo), 200):
            got.update(ex.map(releases, todo[i:i + 200]))
            rel.write_text(json.dumps(got, sort_keys=True), encoding="utf8")
            print("releases", i, "of", len(todo), flush=True)
    dl = json.loads(pop.read_text(encoding="utf8")) if pop.exists() else {}
    live = [p for p in names if isinstance(got.get(p), dict) and dl.get(p) is None]
    plain = [p for p in live if p[0] != "@"]
    api = "https://api.npmjs.org/downloads/point/last-month/"
    for i in range(0, len(plain), 100):
        d = get(api + ",".join(plain[i:i + 100]))
        if isinstance(d, dict):
            dl.update({k: v["downloads"] for k, v in d.items() if isinstance(v, dict)} if len(plain[i:i + 100]) > 1 else {d["package"]: d["downloads"]})
    pop.write_text(json.dumps(dl, sort_keys=True), encoding="utf8")
    for i, p in enumerate(p for p in live if p[0] == "@"):
        d = get(api + p)
        dl[p] = d["downloads"] if isinstance(d, dict) else None
        time.sleep(0.3)
        if i % 100 == 0:
            pop.write_text(json.dumps(dl, sort_keys=True), encoding="utf8")
    pop.write_text(json.dumps(dl, sort_keys=True), encoding="utf8")
    print("done", len(got), "packages;", sum(v == "error" for v in got.values()), "errors;", len(dl), "download counts", flush=True)
