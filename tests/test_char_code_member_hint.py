"""`'0'.code` names the byte literal `b'0'` (compiler/missing_member_checks.dewy).

A character's code point has no member yet; for an ASCII character the byte literal is the
number other languages' `ord`, `.code` or `as u32` give.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = "main = () => {\n    let c = '0'.code\n    printl(c)\n}\n"
WANT = "for an ASCII character's byte write `b'0'`, a `uint8`"


def test_code_member_names_byte_literal(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'bad.dewy', BAD, "string has no field 'code'", WANT)
    assert_error(compiler, tmp_path, 'var.dewy', 'main = () => {\n    let s = "x"\n    printl(s.ord)\n}\n', "string has no field 'ord'", "`let bytes = s as array<uint8>`", "`if bytes.length =? 1`")
    assert_runs(compiler, tmp_path, 'fixed.dewy', BAD.replace("'0'.code", "b'0'"), '48')


def test_code_member_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
