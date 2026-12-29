"""Semantic versions with the ordering npm uses (build metadata ignored)."""
import re
from functools import total_ordering

RX = re.compile(r"v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?")


@total_ordering
class NpmVersion:
    __slots__ = ("key", "text")

    def __init__(self, s):
        m = RX.fullmatch(s.strip())
        if not m:
            raise ValueError(s)
        pre = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in m[4].split(".")) if m[4] else ()
        self.key = (int(m[1]), int(m[2] or 0), int(m[3] or 0), 0 if pre else 1, pre)
        self.text = s

    major = property(lambda self: self.key[0])
    is_prerelease = property(lambda self: self.key[3] == 0)

    def __eq__(self, o):
        return self.key == o.key

    def __lt__(self, o):
        return self.key < o.key

    def __hash__(self):
        return hash(self.key)

    def __str__(self):
        return self.text
