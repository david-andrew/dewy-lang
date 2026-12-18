"""Matching on the result of a function left out after an earlier error reports only that error
(compiler/checks_match_hooks.dewy, match_error through never_cascade).

The left-out body's inferred result is `never`, which gave "type pattern Net is not a member of
never" as a second error.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

SOURCE = """Net:type = [address:int prefix:int]
parse = (text:string) => {
    let x:int = "oops"
    Net[address=1 prefix=2]
}
main = ():>void => {
    match parse("abcd") { n:Net => printl(n.address)  _ => printl"err" }
    let q = parse("x")
    printl(q.prefix)
}
"""


def test_match_on_left_out_result_is_not_reported(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'cascade.dewy', SOURCE, 'type mismatch: expected int, found string')
    assert 'never' not in stderr, stderr
    assert stderr.count('error:') == 1, stderr


def test_match_on_never_value_still_reported(compiler, tmp_path):
    source = 'Net:type = [address:int prefix:int]\nstop = ():>never => exit(3)\nmain = ():>void => {\n    match stop() { n:Net => printl(n.address)  _ => printl"err" }\n}\n'
    res_err = assert_error(compiler, tmp_path, 'never.dewy', source, 'is not a member of never')
    assert res_err
