"""Split a single-use stride between LEA and a scaled address on x64."""
import ctypes
import mmap
import platform
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_selfhost_x64_emit import DRIVER
from tests.waiting import patience

pytestmark = [
    pytest.mark.nightly,
    pytest.mark.skipif(platform.system() != 'Linux' or platform.machine() != 'x86_64',
                       reason='executes x86-64 System V code'),
]


@pytest.fixture(scope='module')
def strides(compiler, tmp_path_factory):
    tmp = tmp_path_factory.mktemp('scaled_mul')
    stems = ('ir_types', 'ir_operands', 'backend_analysis', 'x64_allocate', 'x64_encode', 'x64_emit')
    source, binary = tmp / 'driver.jo', tmp / 'driver'
    source.write_text(''.join(f"use '{ROOT}/compiler/{s}.dewy'\n" for s in stems)
                      + DRIVER.split('main = ():')[0] + r'''
main = ():
    xe_opt_release = true
    loop stride in [10, 12, 16, 18, 20, 24, 36, 40, 72, 14, 28]:
        f = IrFn(nparams=2, ret=0, vtypes=[i8(0), i8(0), i8(3), i8(0), i8(0), i8(0)], kval=[0, 0, stride])
        mul = Ins(.mul, dst=3, a=1, b=2)
        loop mode in [0, 1, 2, 3, 4, 5]:
            use_ins = Ins(.add, dst=4, a=0, b=3)
            if mode == 1: use_ins = Ins(.add, dst=4, a=3, b=0)
            if mode == 2: use_ins = Ins(.load, dst=4, a=0, b=3, c=128+16+1, imm=3)
            if mode == 3: use_ins = Ins(.load, dst=4, a=0, b=3, c=128+256+1, imm=3)
            f.code = [mul, use_ins, Ins(.ret, a=4)]
            if mode == 4: f.code = [mul, use_ins, Ins(.xor, dst=5, a=3, b=4), Ins(.ret, a=5)]
            if mode == 5: f.code = [mul, use_ins, Ins(.xor, dst=5, a=1, b=4), Ins(.ret, a=5)]
            run(f)
            text = "result {stride} {mode}"
            loop i in [16..code.len()): text += " {int(code[i])}"
            print(text)
''')
    subprocess.run([compiler, 'build', source, '--release', '-o', binary],
                   check=True, timeout=patience(120))
    out = subprocess.check_output([binary], text=True, timeout=patience(60))
    result = {}
    for line in out.splitlines():
        if line.startswith('result '):
            stride, mode, *code = map(int, line.split()[1:])
            result[stride, mode] = bytes(code)
    return result


def execute(code, base, index):
    with mmap.mmap(-1, 4096, prot=mmap.PROT_READ | mmap.PROT_WRITE | mmap.PROT_EXEC) as page:
        page.write(code)
        address = ctypes.addressof(ctypes.c_char.from_buffer(page))
        fn = ctypes.CFUNCTYPE(ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64)(address)
        return fn(base, index)


@pytest.mark.parametrize('stride', [10, 12, 16, 18, 20, 24, 36, 40, 72])
def test_scaled_add(strides, stride):
    for mode in (0, 1):
        code = strides[stride, mode]
        if stride == 16:
            assert b'\xc1' in code  # The dead index already permits SHL in place.
        else:
            assert code.count(b'\x8d') == 2  # LEA twice, either operand order
        for index in (0, 123, 2**63 - 1, 2**64 - 1):
            assert execute(code, 27, index) == (27 + index * stride) % 2**64


def test_scaled_signed_load(strides):
    for stride in (10, 12, 16, 18, 20, 24, 36, 40, 72):
        buf = ctypes.create_string_buffer(256)
        buf[stride * 2 + 3] = 0x91
        code = strides[stride, 2]
        assert (b'\xc1' if stride == 16 else b'\x8d') in code
        assert execute(code, ctypes.addressof(buf), 2) == 2**64 - 111


def test_live_source_index(strides):
    code = strides[16, 5]
    assert code.count(b'\x8d') == 2
    assert execute(code, 27, 3) == (27 + 16 * 3) ^ 3


def test_preserve_other_product_uses(strides):
    buf = ctypes.create_string_buffer(256)
    buf[163] = 0xAB
    assert execute(strides[40, 3], ctypes.addressof(buf), 2) == 0xAB  # existing scale
    assert execute(strides[40, 4], 17, 3) == (17 + 120) ^ 120  # product also needed
    for stride in (14, 28):
        assert execute(strides[stride, 0], 17, 3) == 17 + stride * 3
