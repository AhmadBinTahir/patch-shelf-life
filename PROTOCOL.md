# Protocol, fixed before the npm data was analysed

Date: 29 December 2026.

The questions and hypotheses came from exploring PyPI. PyPI results are therefore exploratory. npm is the confirmation sample. When this file was committed, the npm advisory archive had been downloaded but not analysed, and no npm release dates had been fetched.

## Data

- OSV exports of GitHub-reviewed advisories (GHSA records, not withdrawn), downloaded 29 December 2026.
  - PyPI `all.zip`: SHA-256 `de5a2558069bffc297176433d811973a20b9b5b0a3922a76b6e5f8644439d85e`
  - npm `all.zip`: SHA-256 `5ed1f05ff92258b0a37d94e3c036cb9fa260f7ada5d7ab6f927e52fca7c3145f`
- Release dates from the PyPI and npm registries.

## Unit and clock

- A **fix event** is one package on one alert day. The alert day is the later of the advisory's publication and GitHub review dates. Advisories for the same package on the same day form one event.
- **Minimum version**: the lowest stable release available that day that is at or above the highest fixed version announced and outside all ranges announced that day.
- **Latest version**: the newest stable release available that day.
- **Shelf life**: days until a later alert day on which an advisory covers the chosen version. Events still clean on the last day in the data are censored.
- Excluded from the main analysis: fixes released more than 365 days before the alert, and versions already covered by a known advisory on the alert day (reported separately).

## Analysis

Kaplan-Meier share ended by 30, 90, 180 and 365 days. 95% intervals from 1,000 bootstrap resamples of whole packages. Paired comparisons use the same resamples for both policies. No package weights: a follow-up advisory creates a further event, so weights based on event counts would depend on the outcome. One-event-per-package checks use the first event.

## Hypotheses for npm

| | Hypothesis | Confirmed if |
|---|---|---|
| H1 | A minimum version often does not last | lower 95% limit of the 90-day share is above 10% |
| H2 | The latest version lasts longer than the minimum version, where they differ | 95% interval of the 90-day difference (minimum minus latest) is above 0 |
| H3 | Choosing the latest version avoids only a minority of the losses | among differing events whose minimum version ended, the latest version ended the same day or earlier in more than half |
| H4 | Recent history predicts shelf life | 95% interval of the 90-day difference (3 or more prior advisories minus none) is above 0 |
| H5 | Fixes from 2026 last less long than those from 2023-2025 | 95% interval of the 90-day difference is above 0 |

Everything else is descriptive. Every hypothesis is reported whatever the result. Any later change to the code or the method is listed below with its reason.

## Changes after this version

The code and definitions above were not changed before the npm result was computed. Added afterwards, and reported as exploratory unless stated:

- `analysis/extra.py`: history groups by period and among popular packages, median shelf life, weakness-type comparison. It also prints the count for H3 directly.
- `analysis/burden.py`: replay of 2026. It was written and run on PyPI before the npm result was known, but it is not part of the hypotheses.
- `analysis/crosscheck.py`: comparison with the OSV query service.
- `analysis/examples.py`: the packages shown in Figure 1.
- `analysis/revision.py`: checks added after an independent review of the first draft. They covered 2026 by quarter, alerts with full follow-up, weakness types within a package, older branches, and the accuracy of the "three or more" rule. They did not change any hypothesis result.

Clarification: H4 is computed on alerts from 2021 onwards. The committed code did this, but the text above does not say so. `analyze.py` also contains a PyPI comparison of packages with an artificial-intelligence topic, which was run on PyPI after the commit and is reported as descriptive.
