# patch-shelf-life

How long does the version you are told to upgrade to stay free of published vulnerabilities?

This repository holds the protocol, the analysis code, the tests and the aggregate results for the study *After the Patch: How Long a Recommended Upgrade Stays Clean on npm and PyPI*, by Ahmad Bin Tahir.

- [PROTOCOL.md](PROTOCOL.md): definitions and hypotheses, committed before the npm data was analysed.
- `collect/`: downloads release dates from PyPI and npm.
- `analysis/`: `core.py` measures shelf life, `analyze.py` runs the protocol, `crosscheck.py` compares version matching with the OSV query service, `burden.py` replays 2026, and `extra.py` and `revision.py` hold the exploratory checks.
- `results/`: the numbers used in the paper.
- [paper/after-the-patch.pdf](paper/after-the-patch.pdf): the preprint.

## Run it

```sh
pip install -r requirements.txt
python -m pytest -q tests

curl -o pypi.zip https://osv-vulnerabilities.storage.googleapis.com/PyPI/all.zip
curl -o npm.zip https://osv-vulnerabilities.storage.googleapis.com/npm/all.zip
curl -o top_pypi.json https://hugovk.github.io/top-pypi-packages/top-pypi-packages.min.json

python collect/pypi_releases.py pypi.zip pypi_releases.json
python collect/pypi_topics.py pypi_releases.json pypi_topics.json
python collect/npm_releases.py npm.zip npm_releases.json npm_downloads.json

python analysis/analyze.py pypi pypi.zip pypi_releases.json top_pypi.json results/pypi.json pypi_topics.json
python analysis/analyze.py npm npm.zip npm_releases.json npm_downloads.json results/npm.json
```

The OSV exports change every day, so a new download gives slightly different numbers. The protocol lists the hashes of the files used in the paper.

## Reading the numbers

A new advisory does not mean a package is badly made. Projects that look for flaws and report them openly have more advisories. "Clean" here means "no published advisory covers this version", not "secure".

## Licence

MIT
