"""A function over 1 MB of arm64 code, built for aarch64-linux and run under qemu-aarch64: its
float constants follow its code, out of an LDR literal's reach (±1 MB) from loads at its start,
so those are built in registers instead (compiler/arm64_encode.dewy, a_lits_far)."""
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience


def far_constants_program():
    return '\n'.join([
        '$runtime_checks', '',
        'big = (n:int64 x:float64):>float64 => {',
        '    let a:float64 = x * 0.1 + 5e-324', '    let t:int64 = 0', '    let i:int64 = 0',
        '    loop i <? n {', '        i += 1',
        *[f'        t = (t * {k % 89 + 2} + {k}) % 1000003' for k in range(24000)],
        '    }', '    return a * 1e300 + float64(t % 1000) * 0.25', '}',
        'main = (argv:array<string>):>void => {',
        '    printl(big(int64(argv.length) float64(argv.length) * 0.3))', '}', ''])


@pytest.mark.parametrize('flags', [(), ('--release',)], ids=['default', 'release'])
def test_arm64_float_constants_reach_from_large_functions(compiler, tmp_path, flags):
    if (runner := shutil.which('qemu-aarch64')) is None:
        pytest.skip('no qemu-aarch64')
    (tmp_path / 'main.dewy').write_text(far_constants_program())
    binary = tmp_path / 'main'
    built = subprocess.run([compiler, 'build', tmp_path / 'main.dewy', '--target', 'aarch64-linux', *flags,
                            '-o', binary], capture_output=True, text=True, timeout=patience(300), cwd=tmp_path)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([runner, binary, 'a'], capture_output=True, text=True, timeout=patience(300), cwd=tmp_path)
    assert (ran.returncode, ran.stdout) == (0, '6e+298\n'), ran.stderr[-2000:]
