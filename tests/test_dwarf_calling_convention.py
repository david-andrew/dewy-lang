"""Non-C Dewy subprograms carry DW_AT_calling_convention = DW_CC_nocall in DWARF."""
import platform
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

SOURCE = '''$runtime_checks

dewy_add = (x:int64 y:int64):>int64 => {
    let total = x + y
    return total
}

$export
c_add = (x:int64 y:int64):>int64 => {
    let total = x + y
    return total
}

main = ():>void => {
    printl(dewy_add(10 20))
    printl(c_add(3 4))
}
'''


def _parse_subprograms(readelf_out: str) -> dict[str, str]:
    subprograms: dict[str, str] = {}
    blocks = re.split(r'(?=<\d+><[0-9a-fA-F]+>: Abbrev Number:)', readelf_out)
    for block in blocks:
        if 'DW_TAG_subprogram' not in block:
            continue
        m = re.search(r'DW_AT_name\s*:\s*(?:\([^)]*\):\s*)?(\S+)', block)
        if m:
            subprograms[m.group(1)] = block
    return subprograms


@pytest.mark.parametrize('target', [None, 'aarch64-linux'], ids=['native', 'arm64'])
def test_dwarf_nocall_on_non_cabi_subprograms(compiler, tmp_path, target):
    if platform.system() != 'Linux' or not shutil.which('readelf'):
        pytest.skip('Linux with readelf required')
    source = tmp_path / 'cc.dewy'
    source.write_text(SOURCE)
    binary = tmp_path / f'cc_{target or "native"}'
    cmd = [compiler, 'build', source, '-g', '-o', binary]
    if target:
        cmd += ['--target', target]
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    dumped = subprocess.run(['readelf', '--debug-dump=info', binary],
                            capture_output=True, text=True, timeout=patience(60), check=False)
    assert dumped.returncode == 0, dumped.stdout + dumped.stderr
    subs = _parse_subprograms(dumped.stdout)
    assert 'dewy_add' in subs and 'c_add' in subs, sorted(subs)
    assert re.search(r'DW_AT_calling_convention\s*:\s*3\b', subs['dewy_add']), subs['dewy_add']
    assert 'DW_AT_calling_convention' not in subs['c_add'], subs['c_add']


def test_pdb_cabi_frame_register_clean(compiler, tmp_path):
    if not shutil.which('llvm-pdbutil'):
        pytest.skip('llvm-pdbutil required')
    source = tmp_path / 'cc_win.dewy'
    source.write_text(SOURCE)
    binary = tmp_path / 'cc_win.exe'
    built = subprocess.run([compiler, 'build', source, '-g', '--target', 'x86_64-windows', '-o', binary],
                           capture_output=True, text=True, timeout=patience(60), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    dumped = subprocess.run(['llvm-pdbutil', 'dump', '--symbols', binary.with_suffix('.pdb')],
                            capture_output=True, text=True, timeout=patience(60), check=False)
    assert dumped.returncode == 0, dumped.stdout + dumped.stderr
    for name in ('dewy_add', 'c_add'):
        section = dumped.stdout.split(f'`{name}`', 1)[1].split('S_GPROC32', 1)[0]
        found = re.findall(r'S_LOCAL \[size = \d+\] `(\w+)`\s+type=[^,]*, flags = (\w+)', section)
        assert found == [('x', 'param'), ('y', 'param'), ('total', 'none')], (name, section)


def test_gdb_rejects_calling_nocall_dewy_function(compiler, tmp_path):
    if platform.system() != 'Linux' or platform.machine() != 'x86_64' or not shutil.which('gdb'):
        pytest.skip('native Linux x86-64 with GDB required')
    source = tmp_path / 'cc_gdb.dewy'
    source.write_text(SOURCE)
    binary = tmp_path / 'cc_gdb'
    built = subprocess.run([compiler, 'build', source, '-g', '-o', binary],
                           capture_output=True, text=True, timeout=patience(60), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([
        'gdb', '--batch', '-nx', '-ex', 'break dewy_add', '-ex', 'run',
        '-ex', 'print dewy_add(1, 2)', str(binary),
    ], capture_output=True, text=True, timeout=patience(60), check=False)
    combined = ran.stdout + ran.stderr
    assert 'does not follow the target calling convention' in combined, combined
