"""Exercise loop creation in compiler/dewy_reader.dewy and compiler/dewy_reader_state.dewy
and the matching scans in compiler/source_frontend.dewy and compiler/dewy_direct_ops.dewy.
"""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('workers', ['1', '2'], ids=['eager', 'deferred'])
def test_loop_lowering_in_separate_bodies(compiler, tmp_path, workers):
    source = tmp_path / 'regions.dewy'
    source.write_text('''$runtime_checks
let fallback = (n:int64):>int64 => {
    let result:int64 = 0
    loop i in [0..n) {result += i} else {result = 17}
    return result
}
let ordinary = (x:int64):>int64 => {return x + 1}
let nested = ():>int64 => {
    let total:int64 = 0
    loop i in [1 2] and j in [3 4] {
        loop k in [0..i) {total += j} else {total = 100}
    }
    return total
}
let main = ():>void => {
    let value = fallback(0) + ordinary(5) + nested() + fallback(3)
    print("{value}")
}
''')
    binary = tmp_path / 'regions'
    env = dict(os.environ, DEWY_EMIT_WORKERS=workers, DEWY_EMIT_FORCE='1',
               DEWY_NO_CACHE='1', DEWY_PCHECK='1', DEWY_FUSED='1')
    built = subprocess.run([compiler, 'build', source, '-o', binary], env=env,
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(10))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == '37'
