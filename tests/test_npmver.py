import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "analysis"))
from npmver import NpmVersion as N


def test_order_from_the_semver_specification():
    order = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.2.0", "1.10.0", "2.0.0"]
    assert [str(v) for v in sorted(map(N, reversed(order)))] == order


def test_parts():
    assert N("0") == N("0.0.0") and N("1.2.3+build") == N("1.2.3")
    assert N("4.1.0").major == 4 and N("4.1.0-rc.1").is_prerelease and not N("4.1.0").is_prerelease
    with pytest.raises(ValueError):
        N("not a version")
