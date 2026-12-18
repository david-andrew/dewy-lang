"""`min(xs) ?? fallback` says the array is what may be empty and tests it
(compiler/checks_cast_hooks.dewy, optional_error).

Python's `min(xs, default=...)`; the old message offered `.is_empty` on the result.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = 'main = () => {\n    let xs:array<string> = ["b" "a"]\n    let m = min(xs) ?? "none"\n    printl(m)\n}\n'
WANT = '`min` of an array gives an element, and the array is what may be empty'


def test_min_coalesce_tests_the_array(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'bad.dewy', BAD, WANT, '`if xs.length >? 0 {min(xs)} else {"none"}`')
    assert 'is_empty' not in stderr
    assert_error(compiler, tmp_path, 'max.dewy', 'main = () => {\n    let xs:array<int64> = [2 5]\n    printl(max(xs) ?? 0)\n}\n', '`max` of an array gives an element', '`if xs.length >? 0 {max(xs)} else {0}`')
    fixed = BAD.replace('min(xs) ?? "none"', 'if xs.length >? 0 {min(xs)} else {"none"}')
    assert_runs(compiler, tmp_path, 'fixed.dewy', fixed, 'a')


def test_min_coalesce_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
