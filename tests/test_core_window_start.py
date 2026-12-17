"""facts_elements requests the induction. facts_ranges verifies every backedge."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = '''first = (s:string) => {
    let widths = fill(0 s.length)
    let left = 0
    let right = 0
    loop i in [1..s.length) {
        if i <=? right { printl(widths[i - left]) }
        if i >? right { [left right] = [i i+1] }
        # write
    }
}
first("abcd")
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad', [('left', 'int', '4'), ('widths', 'array<int>', '[0]')])
def test_stale_start(compiler, tmp_path, name, ty, bad, write):
    rejected(compiler, tmp_path, mutation(SOURCE, name, ty, bad, write), 'widths[i - left]')


@pytest.mark.parametrize('old,new', [
    ('left = 0', 'left = 3'), ('left = 0', 'left = -3'),
    ('[i i+1]', '[i+2 i+1]'), ('[i i+1]', '[-3 i+1]'),
    ('# write', 'if i =? 1 { left = 4; continue }'),
    ('# write', 'if i >? 0 { [left right] = [i+3 i+4] }'),
    ('# write', 'if i =? 1 { left = -3 }'),
    ('i - left', 'left - i'), ('i - left', 'i - left - 2'),
    ('[1..s.length)', '[1..s.length]'), ('[1..s.length)', '[3,2..0]'),
    ('[1..s.length)', '[1..s.length+1)'), ('# write', 'widths.clear()'),
])
def test_invalid_window(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'widths[')
