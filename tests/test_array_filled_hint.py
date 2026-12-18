"""`array<uint8>.filled(n 0)` names `zeros<uint8>(n)` and `fill(value n)`
(compiler/checks_call_errors.dewy, call_type_member_error).
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = 'main = () => {\n    let a = array<uint8>.filled(4 0)\n    printl(a)\n}\n'
WANT = 'an array of `n` zeros is `zeros<uint8>(n)`, and of `n` copies of a value, `fill(value n)`'


def test_filled_names_zeros_and_fill(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'bad.dewy', BAD, "type array<uint8> has no member 'filled'", WANT)
    assert_runs(compiler, tmp_path, 'fixed.dewy', 'main = () => {\n    let a = zeros<uint8>(4)\n    let b = fill(uint8(7) 2)\n    printl(a b)\n}\n', '[0 0 0 0] [7 7]')


def test_other_missing_member_unchanged(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'other.dewy', 'main = () => printl(array<uint8>.frobnicate(4))\n', "has no member 'frobnicate'")
    assert 'zeros<' not in stderr


def test_filled_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
