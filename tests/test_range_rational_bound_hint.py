"""A range bound made with integer `/` names `//` (compiler/checks_stmt_hooks.dewy, for_error).

Go's and C's `n/2` divides whole numbers; Dewy's gives a fraction, and the range message used to
offer counting in tenths.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = 'main = () => {\n    let n:int64 = 9\n    loop i in [n / 2 - 1, n / 2 - 2..0] { printl(i) }\n}\n'
WANT = '`/` gives an exact fraction, and `//` divides whole numbers (`n // 2`)'


def test_rational_range_bound_names_floor_division(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'bad.dewy', BAD, 'a range counts in whole numbers, not rational', WANT)
    assert 'tenths' not in stderr
    assert_runs(compiler, tmp_path, 'fixed.dewy', BAD.replace(' / ', ' // '), '3\n2\n1\n0')


def test_float_range_bound_keeps_tenths_hint(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'float.dewy', 'main = () => {\n    loop x in [0.0..1.0] { printl(x) }\n}\n', 'tenths')


def test_rational_range_bound_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
