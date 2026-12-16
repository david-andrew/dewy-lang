"""Reverse scans in compiler/source_frontend.dewy and compiler/dewy_direct_ops.dewy."""
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('workers', ['1', '2'], ids=['eager', 'deferred'])
def test_lower_many_combined_loops(compiler, tmp_path, workers):
    # Each lowering appends nodes while older, still unlowered loops are pending.
    source = tmp_path / 'many.dewy'
    source.write_text(
        '$runtime_checks\n'
        'let main = ():>void => {\n'
        '    let total:int64 = 0\n'
        + '    loop i in [1 2] and j in [3 4] { total += i + j }\n' * 80
        + '    print("{total}")\n'
        '}\n'
    )
    env = dict(os.environ, DEWY_EMIT_WORKERS=workers, DEWY_EMIT_FORCE='1',
               DEWY_NO_CACHE='1', DEWY_PCHECK='1', DEWY_FUSED='1')
    binary = tmp_path / 'many'
    built = subprocess.run([compiler, 'build', source, '-o', binary], env=env,
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(10))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == '800'
