"""facts_numeric and facts_capture carry exact_fact_transfer's uint64 cutoff."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SRC = (Path(__file__).parent / 'cases/provergaps23/radix.dewy').read_text()


@pytest.mark.parametrize('subject,ty,bad,site', [
    ('base', 'int64', '100', '    n * uint64(base)'),
    ('n', 'uint64', 'uint64.max', '    n * uint64(base)'),
    ('cutoff', 'uint64', 'uint64.max', '    if n >=? cutoff'),
    ('d', 'uint64', 'uint64.max', '    d * n'),
])
@pytest.mark.parametrize('write', WRITES)
def test_changed_limit(compiler, tmp_path, subject, ty, bad, site, write):
    src = SRC.replace(site, '    # write\n' + site)
    if subject != 'cutoff':
        pos = src.index('=> {', src.index(f'{subject}:{ty}'))
        src = src[:pos].replace(f'{subject}:{ty}', f'arg:{ty}') + src[pos:].replace(
            '=> {', f'=> {{\n    let {subject} = arg', 1)
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), 'fit')


@pytest.mark.parametrize('old,new', [
    ('>=? cutoff', '>? cutoff'),
    ('// 10 + 1', '// 9 + 1'),
    ('// 16 + 1', '// 16 + 2'),
    ('base =? 10', 'base >=? 10'),
    ('n * uint64(base)', 'n * uint64(base + 1)'),
    ('uint64.max // d', 'uint64.max // d + 1'),
    ('uint64.max // d', 'uint64.max % d'),
    ('n >? uint64.max // d', 'n >? uint64.max // 2'),
])
def test_not_a_safe_cutoff(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SRC.replace(old, new), 'fit')
