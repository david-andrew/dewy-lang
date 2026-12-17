"""A fit error suggests `p:int64<(>=? 0)>` only where that bound alone makes the result fit.

An int64 parameter is already bounded by its type: for `a*2` or `a + b`, "nothing
bounds `a`" with a nonnegative declaration is noise, since the result still overflows.
For `1 - a` or `a - xs.length` the declaration is the repair (compiler/witness_ops.dewy
wit_nonnegative_fits).
"""
import subprocess

import pytest

from tests.support import compiler

NOTE = 'or state it where the parameter is declared, `a:int64<(>=? 0)>`'


def program(expr, a_type='int64'):
    return (f'f=(a:{a_type} b:int64):>int64=>{{\n    let xs = [a b]\n    let r:int64 = {expr}\n    r\n}}\n'
            'main=()=>printl(f(1 2))\n')


def check(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    return subprocess.run([compiler, 'check', path], capture_output=True, text=True)


@pytest.mark.parametrize('expr', ['a*2', 'a + b', 'a - b', 'a*b', 'b - a*2', '-5 - a'])
def test_no_bound_note_where_it_cannot_help(compiler, tmp_path, expr):
    result = check(compiler, tmp_path, 'noise', program(expr))
    assert 'fits in int64' in result.stderr, result.stderr
    assert 'nothing bounds' not in result.stderr, result.stderr


@pytest.mark.parametrize('expr', ['1 - a', 'a - xs.length', 'a + (-3)'])
def test_bound_note_where_it_is_the_repair(compiler, tmp_path, expr):
    result = check(compiler, tmp_path, 'helps', program(expr))
    assert NOTE in result.stderr, result.stderr
    fixed = check(compiler, tmp_path, 'fixed', program(expr, 'int64<(>=? 0)>'))
    assert fixed.returncode == 0, fixed.stderr
