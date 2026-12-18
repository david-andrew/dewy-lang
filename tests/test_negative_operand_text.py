"""A negative right operand keeps its parentheses in diagnostics (compiler/witness_nodes.dewy).

`a + (-3)` printed as `a + -3`; the suggested guard now reads as written and compiles.
"""
import subprocess

import pytest

from tests.support import compiler


@pytest.mark.parametrize('expr', ['a + (-3)', 'a - (-3)', 'a*(-3)', 'a + (-b)'])
def test_negative_right_operand_reads_as_written(compiler, tmp_path, expr):
    path = tmp_path / 'negative.dewy'
    body = f'f=(a:int64 b:int64):>int64=>{{let r:int64 = {expr}\nr}}\nmain=()=>printl(f(1 2))\n'
    path.write_text(body)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert f'cannot prove `{expr}` fits in int64' in result.stderr, result.stderr
    guard = f'int64.min <=? ({expr}) and ({expr}) <=? int64.max'
    assert f'help: check it first (`if {guard} …`)' in result.stderr, result.stderr
    path.write_text(f'f=(a:int64 b:int64):>int64=>{{if {guard} {{let r:int64 = {expr}\nreturn r}}\n0}}\nmain=()=>printl(f(1 2))\n')
    fixed = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert fixed.returncode == 0, fixed.stderr
