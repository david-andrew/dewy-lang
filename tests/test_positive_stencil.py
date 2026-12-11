"""facts_range_witness, facts_ranges and facts_slice_prep prove a counted center pixel."""
import subprocess

import pytest

from tests.support import case_source, compiler  # noqa: F401


@pytest.mark.parametrize(('before', 'after'), [
    ('pixels += 1', 'zero(@pixels)'),
    ('pixels += 1', 'let f = ($capture @pixels):>void => { pixels = 0 }; f()'),
    ('pixels += 1', 'let f = @zero; f(@pixels)'),
    ('pixels += 1', '[pixels sum] = [0 sum]'),
    ('pixels += 1', 'pixels = hidden()'),
    ('pixels += 1', 'pixels += 1; defer { zero(@pixels) }'),
    ('pixels += 1', 'let a = [pixels]; loop @v in a { v = 0 }; pixels = a[0]'),
    ('pixels += 1', 'let old = pixels; pixels += 1; pixels = old'),
    ('pixels += 1', 'let a = [0]; a.extend(a); pixels = a[0]'),
    ('pixels += 1', 'late(sum @pixels)'),
    ('pixels += 1', 'break'),
    ('let pixels = 0', 'let pixels = -1'),
    ('dx in [-1..1]', 'dx in [0..0)'),
    ('dx in [-1..1]', 'dx in [-1..0)'),
    ('dy in [-1..1]', 'dy in [-2..-1]'),
    ('0 <=? r', '0 <? r'),
    ('pixels += 1', 'if dy =? 0 { continue }; pixels += 1'),
])
def test_uncertain_count(compiler, tmp_path, before, after):
    source = case_source('positive_stencil/blur').replace(before, after)
    helpers = '''
zero = (@n:int):>void => { n = 0 }
late = (_other:int @n:int):>void => { zero(@n) }
let previous = 2
hidden = ():>int => { previous = 0; previous }
'''
    program = tmp_path / 'counter.dewy'
    program.write_text(helpers + source)
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True)
    assert result.returncode and 'divisor' in result.stderr, result.stderr
