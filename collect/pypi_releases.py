"""Fetch the first upload time of every release of each PyPI package that has a reviewed advisory."""
import gzip, json, sys, urllib.request, urllib.error, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from packaging.utils import InvalidSdistFilename, InvalidWheelFilename, parse_sdist_filename, parse_wheel_filename, canonicalize_name
from packaging.version import InvalidVersion


def packages(zip_path):
    names = set()
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            if n.startswith("GHSA"):
                for a in json.loads(z.read(n)).get("affected", []):
                    if a["package"]["ecosystem"] == "PyPI":
                        names.add(canonicalize_name(a["package"]["name"]))
    return sorted(names)


def fetch(name):
    req = urllib.request.Request(f"https://pypi.org/simple/{name}/", headers={
        "Accept": "application/vnd.pypi.simple.v1+json", "Accept-Encoding": "gzip", "User-Agent": "patch-shelf-life-study"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
                files = json.loads(gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body)["files"]
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return name, None
        except Exception:
            pass
    else:
        return name, "error"
    out = {}
    for f in files:
        t = f.get("upload-time")
        try:
            v = parse_wheel_filename(f["filename"])[1] if f["filename"].endswith(".whl") else parse_sdist_filename(f["filename"])[1]
        except (InvalidWheelFilename, InvalidSdistFilename, InvalidVersion):
            continue
        k = str(v)
        if t:
            old = out.get(k)
            out[k] = [min(t, old[0]) if old else t, bool(f.get("yanked")) and (old[1] if old else True)]
    return name, out


if __name__ == "__main__":
    src, dst = sys.argv[1], Path(sys.argv[2])
    got = json.loads(dst.read_text()) if dst.exists() else {}
    todo = [p for p in packages(src) if got.get(p, "error") == "error"]
    with ThreadPoolExecutor(12) as ex:
        for i in range(0, len(todo), 200):
            got.update(ex.map(fetch, todo[i:i + 200]))
            dst.write_text(json.dumps(got, sort_keys=True))
            print(i, flush=True)
    dst.write_text(json.dumps(got, sort_keys=True))
    print(len(got), "packages;", sum(v is None for v in got.values()), "not on PyPI;", sum(v == "error" for v in got.values()), "errors")
