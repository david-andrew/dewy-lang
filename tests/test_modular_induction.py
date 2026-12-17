"""Exact modular range products in compiler/exact_emit.dewy and compiler/lower_group.dewy."""

from pathlib import Path
import re
import subprocess

from tests.support import compiler


def test_modular_induction(compiler, tmp_path):
    cases = Path(__file__).parent / 'cases' / 'modular_induction'

    def body(case, name):
        built = subprocess.run([compiler, 'build', cases / (case + '.dewy'),
                                '--ir', '-o', tmp_path / case], capture_output=True, text=True)
        assert built.returncode == 0, built.stderr
        return next(fn for fn in re.split(r'^fn ', built.stdout, flags=re.MULTILINE)
                    if fn.startswith('f_' + name + '_'))

    sample = body('stride', 'sample')
    assert ' = select ' in sample
    assert ' = mul ' not in sample and 'overflow_mul' not in sample
    assert 'overflow_mul' in body('mutable', 'changed')
