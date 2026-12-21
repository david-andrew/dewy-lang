"""A release loop whose only calls are cold starts on a 32-byte boundary, as a call-free loop does.

compiler/x64_emit.dewy x_loop_has_call: a push's growth call and a failed check's call move out
of line in release builds, so they no longer take the loop out of the decoded-instruction stream.
Counting them left such loops (bench/arena.dewy's row fill) wherever the code before them ended,
and the kernel's speed then moved by up to a fifth with unrelated functions placed before it.
"""
import platform
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience

PROGRAM = '''$runtime_checks
fill = (n:int64 seed:int64):>array<array<int64>> => {
    let table:array<array<int64>>=[]
    let s=seed
    loop r in [0..n) {
        let row:array<int64>=[]
        loop c in [0..8) {
            s=(s*1103515245+12345)%2147483648
            row.push(s%1000)
        }
        table.push(row)
    }
    table
}
main = (args:array<string>):>void => {
    let t=fill(int64(args.length) * 100 1)
    printl"{t.length} {t[0][0]}"
}
'''


def test_loops_with_only_cold_calls_start_on_32_byte_boundaries(compiler, tmp_path):
    objdump = shutil.which('objdump')
    if platform.system() != 'Linux' or platform.machine().lower() not in ('x86_64', 'amd64') or not objdump:
        pytest.skip('requires an x86-64 Linux host and objdump')
    (tmp_path / 'fill.dewy').write_text(PROGRAM)
    binary = tmp_path / 'fill'
    built = subprocess.run([compiler, 'build', tmp_path / 'fill.dewy', '--release', '-o', binary],
                           capture_output=True, text=True, timeout=patience(60), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary, 'a'], capture_output=True, text=True, timeout=patience(10), check=False)
    assert (ran.returncode, ran.stdout) == (0, '200 590\n'), ran.stdout + ran.stderr
    dumped = subprocess.run([objdump, '-d', binary], capture_output=True, text=True,
                            timeout=patience(10), check=True).stdout
    body = re.search(r'^[0-9a-f]+ <fill[_0-9]*>:\n(.*?)\n\n', dumped, re.M | re.S)
    assert body, dumped[:2000]
    heads = []
    for line in body[1].splitlines():
        match = re.match(r'\s*([0-9a-f]+):\s+(?:[0-9a-f]{2}\s+)+\s*j\S+\s+([0-9a-f]+)\s', line)
        if match and int(match[2], 16) < int(match[1], 16):
            heads.append(int(match[2], 16))
    assert len(heads) == 2, body[1]
    assert all(head % 32 == 0 for head in heads), [hex(head) for head in heads]
