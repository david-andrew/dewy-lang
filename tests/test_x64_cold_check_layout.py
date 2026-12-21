"""A loop's check whose failure goes out of line keeps its compare and jump off a 32-byte boundary.

compiler/x64_emit.dewy cmp_branch_pad: in release builds a failed index check's call moves to
cold code (x_cold_if_end), so the fused compare and near jump run on every pass. Some x86 CPUs
(the Skylake family's JCC erratum) stop caching a loop's decoded instructions when such a pair
crosses or ends on a 32-byte boundary, which made release slower than default builds on
bench/managed_params.dewy. x_cold_arm pads that pair as it does a far branch.
"""
import platform
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROBES = 16


def program():
    lines = ['$runtime_checks']
    for k in range(PROBES):
        shifts = ''.join(f' + (i >> {s + 1})' for s in range(k % 8))
        lines.append(f'probe{k} = (xs:array<int64> n:int64):>int64 => {{\n'
                     f'    let t:int64 = {k}\n'
                     f'    loop i in [0..n) {{t += xs[(i{shifts}) % 5]{" * 3" * (k // 8)}}}\n'
                     f'    t\n}}')
    calls = ' + '.join(f'probe{k}(xs 1000)' for k in range(PROBES))
    lines.append(f'main = ():>void => {{\n    let xs:array<int64> = [1 2 3 4 5]\n    printl({calls})\n}}')
    return '\n'.join(lines) + '\n'


def pairs(objdump, binary, symbol):
    dumped = subprocess.run([objdump, '-d', f'--disassemble={symbol}', binary],
                            capture_output=True, text=True, timeout=patience(10), check=True)
    instructions, targets = [], {}
    for line in dumped.stdout.splitlines():
        match = re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*(\S+)(.*)', line)
        if match:
            addr = int(match[1], 16)
            instructions.append((addr, len(match[2].split()), match[3]))
            jump = re.search(r'\s([0-9a-f]+)\s+<', match[4])
            if match[3].startswith('j') and jump:
                targets[addr] = int(jump[1], 16)
    loops = [(targets[a], a) for a, _, _ in instructions if a in targets and targets[a] < a]
    return dumped.stdout, [(c, b) for c, b in zip(instructions, instructions[1:])
                           if c[2].startswith('cmp') and b[2].startswith('j') and b[2] != 'jmp'
                           and any(s <= c[0] <= e for s, e in loops)
                           and abs(targets.get(b[0], b[0]) - b[0]) >= 128]


def test_cold_check_pairs_in_loops_stay_off_32_byte_boundaries(compiler, tmp_path):
    objdump = shutil.which('objdump')
    if platform.system() != 'Linux' or platform.machine().lower() not in ('x86_64', 'amd64') or not objdump:
        pytest.skip('requires an x86-64 Linux host and objdump')
    source = tmp_path / 'checks.dewy'
    source.write_text(program())
    binary = tmp_path / 'checks'
    built = subprocess.run([compiler, 'build', source, '--release', '-o', binary],
                           capture_output=True, text=True, timeout=patience(60), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(10), check=False)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    checked = 0
    for k in range(PROBES):
        text, found = pairs(objdump, binary, f'probe{k}')
        for compare, branch in found:
            # (the fused pair neither crosses nor ends on the 32-byte boundary)
            assert compare[0] // 32 == (branch[0] + branch[1]) // 32, text
            checked += 1
    assert checked >= PROBES, 'no cold check pairs found in the probes'
