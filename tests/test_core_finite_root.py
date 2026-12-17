"""float_ops and facts_capture retain independent endpoints through a checked root."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps19/finite_root.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad,where', [
    ('n', 'int', '0', '# input'),
    ('root', 'float64', 'float64(0.5)', '# float'),
    ('step', 'int', '0', '# result'),
])
def test_lost_lower_endpoint(compiler, tmp_path, subject, ty, bad, where, write):
    src = mutation(SOURCE, subject, ty, bad, write, where)
    rejected(compiler, tmp_path, src, '24 // step')


@pytest.mark.parametrize('old,new', [
    ('n <=? 0', 'n <? 0'), ('float64(n)', 'float64(n) / 4'),
    ('# float', 'if n =? 1 { root = 0.25 }'),
    ('# float', 'loop n >? 0 { root = 0.25; n -= 1 }'),
    ('# result', 'step -= 1'), ('24 // step', '24 // (step - 1)'),
])
def test_root_can_truncate_to_zero(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), '24 //')


def test_infinite_endpoint_still_needs_guard(compiler, tmp_path):
    rejected(compiler, tmp_path, SOURCE.replace('if not is_finite(root) return', ''), 'is_finite(root)')


def test_finite_root_may_exceed_a_machine_word(compiler, tmp_path):
    rejected(compiler, tmp_path, SOURCE.replace('24 // step', 'int64(step)'), 'larger than `int64.max`')
