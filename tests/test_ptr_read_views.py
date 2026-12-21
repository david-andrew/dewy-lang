"""An alias read through `.ptr[i]`, the pointer indexed where it is made, is still a view.

`let th = g.top` followed by `th.ptr[k]` reads and a write to `g.top` once `th` is dead takes
no count (compiler/lower_group.dewy view_decl, compiler/lower_views.dewy view_ptr_reads_only),
so the write does not copy the array. A pointer that outlives its expression (bound to a
name, passed, stored) or is written through keeps the counted share and its copy, and the
alias keeps its old contents.
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = '''$runtime_checks
Scopes:type = [top:array<int>=[] prev:array<int>=[]]
let scopes = Scopes[]
let saved:ptr<int> = $unsafe (uint64(0) as ptr<int>)
bump = (k:int64):>int => {
    scopes.top[k] = scopes.top[k] + 1
    0
}
peek = (p:ptr<int> k:int64):>int => $unsafe {p[k]}
look = (k:int64):>int => $unsafe {
    let th = scopes.top
'''

TAIL = '''
}
main = () => {
    loop i in [0..20000) scopes.top.push(i)
    let s = 0
    loop i in [0..40) s += look(i)
    printl(s)
}
'''


def run(compiler, tmp_path, body, release=True):
    source = tmp_path / 'program.dewy'
    source.write_text(HEAD + body + TAIL)
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', source, '-o', binary, *(['--release'] if release else [])],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], env={**os.environ, 'DEWY_COPIES': '2'},
                         capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stderr
    return ran.stdout, ran.stderr.count('copied an array')


def test_ptr_indexed_on_the_spot_does_not_copy(compiler, tmp_path):
    body = '''    let e = if k <? th.length {th.ptr[k]} else {0}
    bump(k) + e'''
    assert run(compiler, tmp_path, body) == ('780\n', 0)


@pytest.mark.parametrize('body', [
    '''    let p = th.ptr
    bump(k);
    p[k]''',
    '''    let e = peek(th.ptr k)
    bump(k) + e''',
    '''    saved = th.ptr
    bump(k);
    saved[k]''',
], ids=['bound', 'passed', 'stored'])
def test_ptr_outliving_its_expression_copies(compiler, tmp_path, body):
    # (the pointer reads the old contents: each write copies)
    assert run(compiler, tmp_path, body) == ('780\n', 40)


def test_alias_read_after_the_write_copies(compiler, tmp_path):
    body = '''    let e = th.ptr[k]
    bump(k);
    e + th.ptr[k]'''
    assert run(compiler, tmp_path, body) == ('1560\n', 40)


def test_write_through_the_ptr_copies(compiler, tmp_path):
    body = '''    if k <? th.length {th.ptr[k] = 7}
    bump(k) + th[k]'''
    assert run(compiler, tmp_path, body) == ('280\n', 40)
