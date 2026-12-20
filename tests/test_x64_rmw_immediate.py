"""x64_emit must choose the immediate width at the memory operand's size."""
import shutil
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_selfhost_x64_emit import DRIVER
from tests.waiting import patience

pytestmark = pytest.mark.nightly


def test_dword_rmw_sign_extended_byte(compiler, tmp_path):  # noqa: F811
    # Feed the emitter a constant register directly. Source literals above
    # INT32_MAX normally become separate iconst instructions before emission.
    stems = ('ir_types', 'ir_operands', 'backend_analysis', 'x64_allocate', 'x64_encode', 'x64_emit')
    for stem in stems:
        shutil.copyfile(ROOT / f'compiler/{stem}.dewy', tmp_path / f'{stem}.dewy')
    source, binary = tmp_path / 'driver.jo', tmp_path / 'driver'
    source.write_text(''.join(f"use '{s}.dewy'\n" for s in stems) + DRIVER.split('main = ():')[0] + r'''
main = ():
    loop v in [-129, -128, -1, 127, 128, 0xffffff7f, 0xffffff80, 0xfffffffe, 0xffffffff]:
        f = IrFn(nparams=1, ret=0, vtypes=[i8(0), i8(3), i8(0), i8(0)], kval=[0, v])
        f.code = [Ins(.load, dst=2, a=0, c=4), Ins(.or_, dst=3, a=2, b=1),
                  Ins(.store, a=0, b=3, c=4), Ins(.ret, a=0)]
        run(f)
        # The driver prefixes the function with 16 padding bytes.
        short = v != -129 and v != 128 and v != 0xffffff7f
        assert(code[16] == (if short: u8(0x83) else: u8(0x81)))
        assert(code[18] == u8(v))
''')
    built = subprocess.run([compiler, 'build', source, '--release', '-o', binary],
                           capture_output=True, timeout=patience(90))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, timeout=patience(60))
    assert ran.returncode == 0, ran.stdout + ran.stderr
