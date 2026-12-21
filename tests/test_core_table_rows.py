"""facts_capture: a long literal table keeps the hull of its row lengths.

A table of rows (`[["a" "b"] ...]`) records each row as an indexed element, but once capturing
its rows compacts the state the inventory no longer knows their lengths. The literal now keeps
their hull: a row written as a literal counts its items, any other row its length fact.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


TABLE = (Path(__file__).parent / 'cases/domainsweep14/table_rows.dewy').read_text()
PAIR = 'unpacking requires exactly 2 elements'
TRIPLE = 'unpacking requires exactly 3 elements'


@pytest.mark.parametrize('write', WRITES)
def test_stale_rows(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(TABLE, 'rows', 'array<array<string>>', '[["x"]]', write), PAIR)


@pytest.mark.parametrize('old,new,error', [
    # a row of another length
    ('        ["a5" "b5"]\n', '        ["a5"]\n', PAIR),
    # a row added, or grown, or shrunk, or replaced after the literal
    ('    # write\n', '    rows.push(["x"])\n', PAIR),
    ('    # write\n', '    rows[3].push("x")\n', PAIR),
    ('    # write\n', '    if rows[3].length >? 0 {rows[3].pop;}\n', PAIR),
    ('    # write\n', '    rows[3] = ["x"]\n', PAIR),
    ('    # write\n', '    rows.extend([["x" "y" "z"]])\n', PAIR),
    # a spread row counts what it spreads
    ('        ["a5" "b5"]\n', '        ["a5" more...]\n', PAIR),
    # a row whose length is unknown
    ('    let last = ["c99" "d99" "e99"]\n', '    let last = "c99 d99".split\n', TRIPLE),
    # a row of another known length
    ('    let last = ["c99" "d99" "e99"]\n', '    let last = ["c99" "d99"]\n', TRIPLE),
])
def test_table_rejected(compiler, tmp_path, old, new, error):
    assert old in TABLE
    source = TABLE.replace(old, new, 1)
    if 'more...' in new:
        source = source.replace('    let rows = [\n', '    let more = ["b5" "c5"]\n    let rows = [\n', 1)
    rejected(compiler, tmp_path, source, error)
