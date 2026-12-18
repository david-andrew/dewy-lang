"""`n:0..max_source` names the refinement that takes a named bound (compiler/dewy_reader.dewy,
the integer range type).
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = 'max_source = 100\nf = (n:0..max_source):>int64 => n * 2\nmain = () => printl(f(3))\n'
WANT = "a range type's bounds are integer literals: for a named bound, refine the integer type, `int64<(>=? 0) (<=? max_source)>`"


def test_named_bound_names_refinement(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'bad.dewy', BAD, WANT)
    assert_runs(compiler, tmp_path, 'fixed.dewy', BAD.replace('n:0..max_source', 'n:int64<(>=? 0) (<=? max_source)>'), '6')
    assert_runs(compiler, tmp_path, 'literal.dewy', BAD.replace('max_source)', '100)'), '6')


def test_named_bound_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
