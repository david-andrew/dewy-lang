"""Projection selectors (facts.jo, facts_values.dewy and the other fact modules) name what a
projection of a value holds: two names on one number would make one fact read as the other.
Every named negative selector is unique, apart from the literal ones written in place (-1 a
length, -3 a union's tag, -4 its payload), and above -1000, where the dynamic ranges start
(fact_pure_memo's keys, text ids below -2^30, FACT_DISTINCT below -2^40)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONST = re.compile(r'^\s*const\s+(FACT_[A-Z0-9_]+)\s*(?::\s*\w+)?\s*=\s*(-\d+)\s*$', re.M)
INLINE = {-1: 'length', -3: 'union tag', -4: 'union payload'}


def selectors() -> dict[int, list[str]]:
    found: dict[int, list[str]] = {}
    for path in sorted((ROOT / 'compiler').glob('*')):
        if path.suffix not in ('.jo', '.dewy'):
            continue
        for name, value in CONST.findall(path.read_text()):
            if -1000 < int(value) < 0:
                found.setdefault(int(value), []).append(f'{name} ({path.name})')
    return found


def test_fact_selectors_are_unique():
    found = selectors()
    assert len(found) >= 40, found
    duplicates = {v: names for v, names in found.items() if len(names) > 1}
    assert not duplicates, f'projection selectors sharing a number: {duplicates}'
    clashes = {v: names for v, names in found.items() if v in INLINE}
    assert not clashes, f'named selectors on a literal one ({INLINE}): {clashes}'


def test_fact_selector_guard_sees_duplicates(tmp_path):
    text = 'const FACT_A = -40\nconst FACT_B:int64 = -40\nconst FACT_C = -2\n'
    values = [int(v) for _, v in CONST.findall(text)]
    assert values == [-40, -40, -2]
