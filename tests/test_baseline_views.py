"""Default x86-64 builds bind a dead alias in a loop as a view, as the IR lowering does.

compiler/x64_baseline.dewy bl_view_decl: `let row = grid[i]` in a loop, read before
`grid[i].push(0)`, holds the row without a count, so the push does not copy it on every pass.
A read of the alias after the write, a pointer to it that outlives its expression, or a write
through its `.ptr` keeps the counted share: the write copies and the alias keeps its old
contents. An alias passed on, stored or returned takes its own count where it lands.
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

GRID = '''$runtime_checks
let grid:array<array<int>> = [loop i in [0..4) [loop j in [0..10000) j]]
let kept:array<array<int>> = []
pick = ():>array<int> => {
    loop i in [0..4) {
        let row = grid[i]
        if row.length >? 5 {return row}
    }
    []
}
main = () => {
    let total = 0
    loop i in [0..40) {
        let row = grid[i % 4]
        total += row.sum
BODY
    }
    printl(total)
}
'''

SCOPES = '''$runtime_checks
Scopes:type = [top:array<int>=[] prev:array<int>=[]]
let scopes = Scopes[]
let saved:ptr<int> = $unsafe (uint64(0) as ptr<int>)
bump = (k:int64):>void => {
    scopes.top[k] = scopes.top[k] + 1
}
peek = (p:ptr<int> k:int64):>int => $unsafe {p[k]}
main = () => $unsafe {
    loop i in [0..20000) scopes.top.push(i)
    let s = 0
    loop k in [0..40) {
        let th = scopes.top
BODY
    }
    printl(s)
}
'''


def run(compiler, tmp_path, text):
    source = tmp_path / 'program.dewy'
    source.write_text(text)
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', source, '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], env={**os.environ, 'DEWY_COPIES': '2'},
                         capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stderr
    return ran.stdout, ran.stderr.count('copied an array')


def test_dead_row_alias_does_not_copy(compiler, tmp_path):
    out = run(compiler, tmp_path, GRID.replace('BODY', '        grid[i % 4].push(0)'))
    assert out == ('1999800000\n', 0)


def test_row_read_after_the_push_copies(compiler, tmp_path):
    # (the row keeps its old length: each push copied grid[i % 4] away from it)
    body = '''        grid[i % 4].push(0)
        total += row.length'''
    assert run(compiler, tmp_path, GRID.replace('BODY', body)) == ('2000200180\n', 40)


def test_row_stored_before_the_push_keeps_its_contents(compiler, tmp_path):
    # (the stored row takes its count: the push copies grid[i % 4] away from it)
    body = '''        kept.push(row)
        grid[i % 4].push(0)
        total += kept[i].length'''
    assert run(compiler, tmp_path, GRID.replace('BODY', body)) == ('2000200180\n', 40)


def test_returned_row_keeps_its_contents(compiler, tmp_path):
    body = '''        let first = pick()
        grid[0].push(1)
        total += first.length - 10000'''
    assert run(compiler, tmp_path, GRID.replace('BODY', body)) == ('1999800960\n', 40)


def test_ptr_indexed_on_the_spot_does_not_copy(compiler, tmp_path):
    body = '''        let e = if k <? th.length {th.ptr[k]} else {0}
        bump(k)
        s += e'''
    assert run(compiler, tmp_path, SCOPES.replace('BODY', body)) == ('780\n', 0)


@pytest.mark.parametrize('body', [
    '''        let p = th.ptr
        bump(k)
        s += p[k]''',
    '''        let e = peek(th.ptr k)
        bump(k)
        s += e''',
    '''        saved = th.ptr
        bump(k)
        s += saved[k]''',
], ids=['bound', 'passed', 'stored'])
def test_ptr_outliving_its_expression_copies(compiler, tmp_path, body):
    # (the pointer reads the old contents: each write copies)
    assert run(compiler, tmp_path, SCOPES.replace('BODY', body)) == ('780\n', 40)


def test_alias_read_after_the_write_copies(compiler, tmp_path):
    body = '''        let e = th.ptr[k]
        bump(k)
        s += e + th.ptr[k]'''
    assert run(compiler, tmp_path, SCOPES.replace('BODY', body)) == ('1560\n', 40)


def test_write_through_the_ptr_copies(compiler, tmp_path):
    body = '''        if k <? th.length {th.ptr[k] = 7}
        bump(k)
        s += th[k]'''
    assert run(compiler, tmp_path, SCOPES.replace('BODY', body)) == ('280\n', 40)
