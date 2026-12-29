from datetime import date

from packaging.version import Version as V

from test_core import D, END, REL, adv
from burden import replay


def test_policies_on_a_worked_case():
    advs = [adv("a", D(5), ("0", "1.1", "fixed")), adv("b", D(6), ("0", "1.2", "fixed"))]
    start = date(2026, 1, 1)
    assert replay(advs, sorted(REL["p"]), END, "min", start) == (2, 0)
    assert replay(advs, sorted(REL["p"]), END, "latest", start) == (1, 0)


def test_waits_when_no_clean_release_exists():
    advs = [adv("a", D(5), ("0", "3.0", "fixed"))]
    assert replay(advs, sorted(REL["p"]), END, "min", date(2026, 1, 1)) == (1, (D(8) - D(5)).days)
