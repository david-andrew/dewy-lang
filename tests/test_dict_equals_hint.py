"""`["banana"=3]` says a dictionary entry is written with `->` (compiler/dewy_reader.dewy,
the expected-expression error).
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = 'main = () => {\n    let d = ["banana"=3 "apple"=2]\n    printl(d["apple"])\n}\n'
WANT = 'a dictionary entry is written with `->`'


def test_string_key_equals_names_arrow(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'bad.dewy', BAD, "found '='", WANT)
    assert_error(compiler, tmp_path, 'int.dewy', 'main = () => printl([1=2 3=4])\n', WANT)
    assert_runs(compiler, tmp_path, 'fixed.dewy', BAD.replace('"=', '"->'), '2')


def test_record_field_unchanged(compiler, tmp_path):
    assert_runs(compiler, tmp_path, 'record.dewy', 'main = () => {\n    let p = [name="a" age=3]\n    printl(p.age)\n}\n', '3')


def test_dict_equals_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
