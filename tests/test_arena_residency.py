"""arena_ops records scoped calls, driver_compile publishes arena_residency
proofs and lower_group omits only the proven version's table cleanup.
"""
from pathlib import Path
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience
from tools.compiler import bench


CASES = Path(__file__).parent / 'cases' / 'arena_residency'


def bodies(compiler, tmp_path, name):
    source = bench.prepare_source('arena', tmp_path) if name == 'arena' else CASES / f'{name}.dewy'
    binary = tmp_path / name
    ir = subprocess.check_output([compiler, 'build', source, '--ir', '-o', binary],
                                 text=True, timeout=patience(60))
    return {fn.split()[0]: fn for fn in re.split(r'^fn ', ir, flags=re.M)[1:]}


def test_only_the_scoped_invocation_omits_both_exit_drops(compiler, tmp_path):
    functions = bodies(compiler, tmp_path, 'mixed')
    [ordinary] = [body for name, body in functions.items() if re.fullmatch(r'f_total_\d+', name)]
    [scoped] = [body for name, body in functions.items() if re.fullmatch(r'f_total_\d+_arena_\d+', name)]
    # CALL_RC_DEC = 5. The early return and the normal exit both drop the heap table.
    assert len(re.findall(r'\bcall .* c=5 ', ordinary)) == 2, ordinary
    assert not re.search(r'\bcall .* c=5 ', scoped), scoped


def test_arena_kernel_keeps_no_row_or_table_rc_calls(compiler, tmp_path):
    functions = bodies(compiler, tmp_path, 'arena')
    [scoped] = [body for name, body in functions.items() if name.startswith('f_round_total_') and '_arena_' in name]
    assert not re.search(r'\bcall .* c=[45] ', scoped), scoped


@pytest.mark.parametrize('case,fn', [('borrowed', 'borrowed'), ('global_row', 'with_global'),
                                     ('promoted', 'build'), ('managed', 'labels')])
def test_unproven_table_keeps_ordinary_lowering(compiler, tmp_path, case, fn):
    functions = bodies(compiler, tmp_path, case)
    assert any(re.fullmatch(rf'f_{fn}_\d+', name) for name in functions)
    assert not any(name.startswith(f'f_{fn}_') and '_arena_' in name for name in functions)
