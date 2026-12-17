"""facts_slice_prep requests a hull. facts_capture checks every write in the copy."""
from pathlib import Path
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps18/copy.dewy').read_text()
USE = 'chr(a)'
BAD = '9223372036854775808'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,site', [('out', '# body'), ('codes', '# append'), ('codes', '# write')])
def test_bad_copy(compiler, tmp_path, write, name, site):
    src = mutation(SOURCE, name, 'array<int>', f'[{BAD}]', write, site)
    rejected(compiler, tmp_path, src, USE)


@pytest.mark.parametrize('old,new', [
    ('x <? 65 or ', ''), (' or x >? 90', ''),
    ('xs[i]', f'xs[i] + {BAD}'), ('xs[i]', BAD),
    ('# body', 'out[0] = ' + BAD), ('# body', 'return [' + BAD + ']'),
    ('# append', 'codes.push(' + BAD + ')'),
    ('[0..xs.length)', '[0..xs.length]'),
    ('out[xs.length-1-i]', 'xs[i] = ' + BAD + '; out[xs.length-1-i]'),
    ('# write', 'codes.extend([' + BAD + '])'),
])
def test_unbounded_result(compiler, tmp_path, old, new):
    src = SOURCE.replace(old, new)
    rejected(compiler, tmp_path, src, 'xs[' if new.endswith('length]') else USE)


def test_unfilled_slots_include_zero(compiler, tmp_path):
    src = SOURCE.replace('out[xs.length-1-i]', 'out[0]').replace('chr(a)', '100 // a')
    rejected(compiler, tmp_path, src, '100 // a')
