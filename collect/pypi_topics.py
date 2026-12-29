"""Record which PyPI packages declare the 'Artificial Intelligence' topic classifier."""
import gzip, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def fetch(p):
    req = urllib.request.Request(f"https://pypi.org/pypi/{p}/json", headers={"Accept-Encoding": "gzip", "User-Agent": "patch-shelf-life-study"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                b = r.read()
                i = json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)["info"]
                return p, {"ai": any("Artificial Intelligence" in c for c in i.get("classifiers") or []), "summary": i.get("summary"), "keywords": i.get("keywords")}
        except Exception:
            pass
    return p, None

names = [p for p, v in json.loads(Path(sys.argv[1]).read_text()).items() if isinstance(v, dict)]
dst = Path(sys.argv[2]); got = json.loads(dst.read_text()) if dst.exists() else {}
todo = [p for p in names if not got.get(p)]
with ThreadPoolExecutor(8) as ex:
    for i in range(0, len(todo), 200):
        got.update(ex.map(fetch, todo[i:i + 200])); dst.write_text(json.dumps(got, sort_keys=True)); print(i, flush=True)
print(len(got), sum(v is None for v in got.values()), "failed;", sum(bool(v and v["ai"]) for v in got.values()), "AI topic")
