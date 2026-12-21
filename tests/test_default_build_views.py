"""Default builds bind a dead alias in a loop as a view too, where they lower through the IR.

compiler/lower_group.dewy view_decl runs in default builds without debug information for a
local declared in a loop, where a copy would repeat, not only in release: `let row = grid[i]`
read before `grid[i].push(0)` no longer copies the row on every pass. (Linux x86-64 default builds emit most functions directly, x64_baseline.dewy,
which keeps the counted share; ARM64 lowers every function through the IR.) A read of the
alias after the write still sees the old contents.
"""
import os
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROWS = '''$runtime_checks
main = () => {
    let grid:array<array<int>> = [loop i in [0..4) [loop j in [0..10000) j]]
    let total = 0
    loop i in [0..4) {
        let row = grid[i]
        total += row.sum
        grid[i].push(0)
BODY
    }
    printl(total)
}
'''


def run_arm64(compiler, tmp_path, source_text):
    qemu = shutil.which('qemu-aarch64') or shutil.which('qemu-aarch64-static')
    if qemu is None:
        pytest.skip('QEMU is needed to run an ARM64 build')
    source = tmp_path / 'program.dewy'
    source.write_text(source_text)
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', source, '-o', binary, '--target', 'aarch64-linux'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([qemu, binary], env={**os.environ, 'DEWY_COPIES': '2'},
                         capture_output=True, text=True, timeout=patience(60))
    assert ran.returncode == 0, ran.stderr
    return ran.stdout, ran.stderr.count('copied an array')


def test_dead_row_alias_is_a_view(compiler, tmp_path):
    assert run_arm64(compiler, tmp_path, ROWS.replace('BODY\n', '')) == ('199980000\n', 0)


def test_row_read_after_the_push_copies(compiler, tmp_path):
    # (row keeps its 10000 elements: the push copied grid[i] away from it)
    out = run_arm64(compiler, tmp_path, ROWS.replace('BODY', '        total += row.length'))
    assert out == ('200020000\n', 4)
