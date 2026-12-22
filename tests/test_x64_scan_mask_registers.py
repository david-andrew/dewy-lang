"""Byte search loops take a mask register that needs no REX prefix when one is free.

compiler/x64_allocate.dewy ra_scan_low_regs picks, for each findbyte and findb, a register that no
value holds at the operation (rsi or rdi, or rbx or rbp when the function saves it anyway);
compiler/x64_emit.dewy emit_findbyte and emit_findb use it for the mask in place of the result's
register. It runs only in functions whose operand layouts carry IR_SCAN (compiler/ir_operands.dewy,
compiler/backend_analysis.dewy x_has_scan). In bench/byte_scan.dewy's release build the search is
inlined into main, whose result went to r12: each mask instruction took a byte more, and the
16-byte loop no longer fit one 32-byte window (about 16% slower than the default build).
"""
import platform
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience
from tools.compiler.bench import COUNTS, prepare_source


def test_inlined_byte_search_masks_avoid_rex_registers(compiler, tmp_path):
    objdump = shutil.which('objdump')
    if platform.system() != 'Linux' or platform.machine().lower() not in ('x86_64', 'amd64') or not objdump:
        pytest.skip('requires an x86-64 Linux host and objdump')
    source = prepare_source('byte_scan', tmp_path)
    outputs = []
    for mode in ('default', 'release'):
        binary = tmp_path / f'byte_scan-{mode}'
        built = subprocess.run([compiler, 'build', source, *(['--release'] if mode == 'release' else []),
                                '-o', binary], capture_output=True, text=True, timeout=patience(120))
        assert built.returncode == 0, built.stdout + built.stderr
        ran = subprocess.run([binary, str(COUNTS['byte_scan'] // 10)], capture_output=True, text=True,
                             timeout=patience(30))
        assert ran.returncode == 0, ran.stdout + ran.stderr
        outputs.append(ran.stdout.split()[0])
    assert outputs[0] == outputs[1]
    dumped = subprocess.run([objdump, '-d', '--disassemble=main', tmp_path / 'byte_scan-release'],
                            capture_output=True, text=True, timeout=patience(10), check=True).stdout
    masks = re.findall(r'pmovmskb\s+%xmm\d+,%(\w+)', dumped)
    assert masks, dumped[-3000:]
    assert not [m for m in masks if re.fullmatch(r'r\d+d?', m)], masks
