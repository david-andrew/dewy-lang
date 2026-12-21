"""facts_pushes, facts_slice_prep: indices pushed into a local record's array field keep their range.

`s.peaks.push(i)` with i from `[1..xs.length - 1)`, then `loop i in s.peaks {xs[i]}`, proves as it
does for a local array: the loop's push frame takes the field as a candidate. Every other write to
the field or the record, in the loop or after it, drops that range.
"""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


def program(inside='', after='', before=''):
    return f'''S:type = [peaks:array<int> count:int]
{before}main = ():>void => {{
    let xs:array<float64> = [1.0 3.0 2.0 5.0 4.0]
    let s = S[[] 0]
    loop i in [1..xs.length - 1) {{
        if xs[i] >? xs[i - 1] and xs[i] >? xs[i + 1] {{ s.peaks.push(i) }}
        {inside}
    }}
    {after}
    loop i in s.peaks {{ printl(xs[i]) }}
}}
'''


UNPROVEN = 'in bounds: `xs[i]` needs'
GROW = 'grow = (@r:S):>void => { r.peaks.push(9) }\n'
GROW_FIELD = 'grow = (@r:array<int>):>void => { r.push(9) }\n'


@pytest.mark.parametrize('inside,after,before', [
    ('if i =? 2 { s.peaks = [9] }', '', ''),
    ('if i =? 2 { s.peaks.push(9) }', '', ''),
    ('grow(@s)', '', GROW),
    ('grow(@s.peaks)', '', GROW_FIELD),
    ('if i =? 2 { s = S[[9] 0] }', '', ''),
    ('if s.peaks.length >? 0 { s.peaks[0] = 9 }', '', ''),
    ('let r = @s; r.peaks.push(9)', '', ''),
    ('s.count = bump(@s)', '', 'bump = (@r:S):>int => { r.peaks.push(9); 1 }\n'),
    ('', 's.peaks = [9]', ''),
    ('', 's.peaks.push(9)', ''),
    ('', 'grow(@s)', GROW),
    ('', 'grow(@s.peaks)', GROW_FIELD),
    ('', 's = S[[9] 0]', ''),
    ('', 'if s.peaks.length >? 0 { s.peaks[0] = 9 }', ''),
])
def test_written_field_rejected(compiler, tmp_path, inside, after, before):
    rejected(compiler, tmp_path, program(inside, after, before), UNPROVEN)


def test_copy_written_rejected(compiler, tmp_path):
    source = program(after='let t = s; t.peaks.push(9); loop i in t.peaks { printl(xs[i]) }')
    rejected(compiler, tmp_path, source, UNPROVEN)
