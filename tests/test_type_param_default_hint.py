"""`<T K=T>(...)` says a function's type parameters take no defaults and how inference fills one
(compiler/dewy_reader.dewy, rd_dc_type_param_default).
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = 'pick = <T K=T>(a:T b:K):>T => a\nmain = () => printl(pick(1 2))\n'
WANT = "a function's type parameters take no defaults: write `<T K>`"


def test_type_param_default_says_none(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'bad.dewy', BAD, WANT, '`key:((T):>K) = (x:T) => x`')
    assert_runs(compiler, tmp_path, 'fixed.dewy', 'pick = <T K>(a:T _b:K):>T => a\nmain = () => printl(pick(1 2))\n', '1')
    source = 'smallest = <T K>(xs:array<T> key:((T):>K) = (x:T) => x):>T => xs[0]\nmain = () => printl(smallest([3 1 2]))\n'
    assert_runs(compiler, tmp_path, 'inferred.dewy', source, '3')


def test_type_param_default_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
