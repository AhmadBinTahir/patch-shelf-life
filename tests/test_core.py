import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from packaging.version import Version as V

sys.path.insert(0, str(Path(__file__).parents[1] / "analysis"))
from core import Advisory, fixes, intervals, km, km_curves


def adv(i, d, *iv):
    return Advisory(i, d, d, tuple((V(a), V(b) if b else None, k) for a, b, k in iv), frozenset(), "", "", frozenset())


D = lambda m, d=1: date(2026, m, d)
END = D(12)
REL = {"p": [(V(v), D(m)) for v, m in (("1.0", 1), ("1.1", 2), ("1.2", 3), ("2.0", 4), ("3.0", 8))]}


def test_range_ends():
    a = adv("x", D(1), ("0", "1.1", "fixed"))
    assert a.covers(V("1.0")) and not a.covers(V("1.1"))
    assert adv("x", D(1), ("0", "1.1", "last")).covers(V("1.1"))
    assert adv("x", D(1), ("1.0", None, "open")).covers(V("9"))
    assert not adv("x", D(1), ("1.0", None, "open")).covers(V("0.9"))


def test_intervals_reads_several_branches():
    got = intervals([{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "1"}, {"introduced": "2"}, {"last_affected": "3"}]}], [], V)
    assert got == ((V("0"), V("1"), "fixed"), (V("2"), V("3"), "last"))


def test_minimum_ends_before_latest():
    f = fixes({"p": [adv("a", D(5), ("0", "1.1", "fixed")), adv("b", D(6), ("0", "1.2", "fixed"))]}, REL, END)
    assert (str(f[0].minimum), str(f[0].latest)) == ("1.1", "2.0")
    assert f[0].end_min == (31, True, ("b",))
    assert f[0].end_lat == ((END - D(5)).days, False, ())
    assert f[1].prior == 1


def test_same_day_advisories_are_one_event():
    f = fixes({"p": [adv("a", D(5), ("0", "1.1", "fixed")), adv("b", D(5), ("0", "1.2", "fixed"))]}, REL, END)
    assert len(f) == 1 and str(f[0].minimum) == "1.2" and not f[0].end_min[1]


def test_future_release_is_not_available():
    f = fixes({"p": [adv("a", D(5), ("0", "1.1", "fixed"))]}, REL, END)
    assert str(f[0].latest) == "2.0"
    assert fixes({"p": [adv("a", D(5), ("0", "3.0", "fixed"))]}, REL, END) == []


def test_already_covered_version_is_flagged():
    f = fixes({"p": [adv("a", D(5), ("0", None, "open")), adv("b", D(6), ("0", "1.1", "fixed"))]}, REL, END)
    assert f[0].dirty_min and f[0].dirty_lat


def test_km_against_hand_calculation():
    rows = [(1, True), (2, False), (3, True), (4, False)]
    assert km(rows, 1) == pytest.approx(0.25)
    assert km(rows, 3) == pytest.approx(1 - 0.75 * 0.5)


def test_weighted_km_matches_plain_km_and_repetition():
    t, o = np.array([1, 2, 3, 4, 3]), np.array([1, 0, 1, 0, 1])
    rows = list(zip(t.tolist(), o.astype(bool).tolist()))
    grid = np.array([0, 1, 3, 9])
    assert km_curves(t, o, np.ones(5), grid) == pytest.approx([km(rows, g) for g in grid])
    w = np.array([2, 1, 1, 3, 1])
    assert km_curves(t, o, w.astype(float), grid) == pytest.approx(km_curves(np.repeat(t, w), np.repeat(o, w), np.ones(8), grid))


def test_major_policy_stays_on_the_branch():
    f = fixes({"p": [adv("a", D(5), ("0", "1.1", "fixed"))]}, REL, END)[0]
    assert (str(f.minimum), str(f.major), str(f.latest)) == ("1.1", "1.2", "2.0")
