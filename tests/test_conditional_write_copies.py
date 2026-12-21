"""A copy-on-write check stays at a write some loop passes skip, for an array that starts as a share.

compiler/lower_uniqueness.dewy notes which writes run on every pass of a loop, and
compiler/lower_group.dewy (uq_begin, fp_begin) hoists the check in front of the loop only
for those: `let fast = code` written under an `if` copies when a pass writes it, not on
every entry to the loop. Values stay values: `code` keeps its contents either way.
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = '''$runtime_checks
make = ():>array<int> => {
    let code:array<int> = []
    loop i in [0..10000) code.push(i)
    code
}
'''

MAIN = '''
main = () => {
    let code = make()
    let s = 0
    loop i in [0..10) s += step(code [1 2 3])
    loop i in [0..4) s += step(code [1 5 5])
    printl(s)
    printl(code[0])
}
'''


def copies(compiler, tmp_path, body, release=True):
    source = tmp_path / 'program.dewy'
    source.write_text(HEAD + body + MAIN)
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', source, '-o', binary, *(['--release'] if release else [])],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], env={**os.environ, 'DEWY_COPIES': '2'},
                         capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stderr
    return ran.stdout, ran.stderr.count('copied an array')


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_branch_write_copies_only_when_taken(compiler, tmp_path, release):
    body = '''
step = (code:array<int> checks:array<int>):>int => {
    let fast = code
    loop c in checks {
        if c =? 5 {fast[0] = fast[0] + 1}
    }
    fast[0] + code[0]
}
'''
    # (one copy for each of the 4 calls that write, none for the 10 that do not)
    assert copies(compiler, tmp_path, body, release) == ('8\n0\n', 4)


def test_write_after_continue_copies_only_when_reached(compiler, tmp_path):
    body = '''
step = (code:array<int> checks:array<int>):>int => {
    let fast = code
    loop c in checks {
        if c not=? 5 {continue}
        fast[0] = fast[0] + 1
    }
    fast[0] + code[0]
}
'''
    assert copies(compiler, tmp_path, body) == ('8\n0\n', 4)


def test_write_on_every_pass_copies_once_per_call(compiler, tmp_path):
    body = '''
step = (code:array<int> checks:array<int>):>int => {
    let fast = code
    loop c in checks {fast[0] = fast[0] + c}
    fast[0] + code[0]
}
'''
    # (every call writes: one copy each, not one per pass)
    assert copies(compiler, tmp_path, body) == ('104\n0\n', 14)


def test_share_read_after_the_write_keeps_its_value(compiler, tmp_path):
    body = '''
step = (code:array<int> checks:array<int>):>int => {
    let fast = code
    loop c in checks {
        if c =? 5 {fast[1] = 100}
    }
    fast[1] * 1000 + code[1]
}
'''
    # (10 calls give 1001 each, 4 give 100001)
    assert copies(compiler, tmp_path, body) == ('410014\n0\n', 4)


def test_fresh_array_written_in_a_branch_is_not_copied(compiler, tmp_path):
    body = '''
step = (code:array<int> checks:array<int>):>int => {
    let fast:array<int> = [0 0 0]
    loop c in checks {
        if c =? 5 {fast[0] = fast[0] + 1}
    }
    fast[0] + code[0]
}
'''
    assert copies(compiler, tmp_path, body) == ('8\n0\n', 0)


def test_element_share_written_in_a_branch(compiler, tmp_path):
    source = tmp_path / 'program.dewy'
    source.write_text('''$runtime_checks
step = (grid:array<array<int>> checks:array<int>):>int => {
    let row = grid[0]
    loop c in checks {
        if c =? 5 {row[0] = row[0] + 1}
    }
    row[0] + grid[0][0]
}
main = () => {
    let grid:array<array<int>> = [loop i in [0..2) [loop j in [0..10000) j]]
    let s = 0
    loop i in [0..10) s += step(grid [1 2 3])
    loop i in [0..4) s += step(grid [1 5 5])
    printl(s)
}
''')
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', source, '-o', binary, '--release'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], env={**os.environ, 'DEWY_COPIES': '2'},
                         capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stderr
    assert (ran.stdout, ran.stderr.count('copied an array')) == ('8\n', 4)
