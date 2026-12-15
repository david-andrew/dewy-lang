"""A panic's call ends the program, so the arm64 allocator keeps values in argument registers
across it; its arguments then move in parallel (compiler/arm64_emit.dewy, a_call_args_parallel).
Here the array's length sits in x0, where the index goes: the report must keep the length."""
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience

GUARDED = """$runtime_checks

let left:array<int64>=[]
let right:array<int64>=[]
sum=(stop:int64 shift:int64):>int64=>{
    let total:int64=0
    loop i in [0..stop) {total+=left[i+shift]+right[i+shift]}
    return total
}
main=(args:array<string>):>void=>{
    left=[10 20 30]
    right=[1 2 3 4]
    exit(sum(8 -args.length))
}
"""


@pytest.mark.parametrize('flags', [(), ('--release',)], ids=['default', 'release'])
def test_arm64_panic_arguments_keep_their_values(compiler, tmp_path, flags):
    if (runner := shutil.which('qemu-aarch64')) is None:
        pytest.skip('no qemu-aarch64')
    (tmp_path / 'main.dewy').write_text(GUARDED)
    binary = tmp_path / 'main'
    built = subprocess.run([compiler, 'build', tmp_path / 'main.dewy', '--target', 'aarch64-linux', *flags,
                            '-o', binary], capture_output=True, text=True, timeout=patience(300), cwd=tmp_path)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([runner, binary], capture_output=True, text=True, timeout=patience(300), cwd=tmp_path)
    assert ran.returncode == 101 and 'index -1 out of bounds (length 3)' in ran.stderr, ran.stderr[-2000:]
