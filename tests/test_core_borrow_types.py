"""mutable_argument_routes must rule out both identity and nested storage.

The direct arena call has the shape of string_domains calling ld_literals.
The pinned bootstrap compiler still needs its local copy.
"""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


OVERLAP = 'mutable arguments 1 and 2 overlap'
CASES = Path(__file__).parent / 'cases' / 'borrow_types'


@pytest.mark.parametrize('call', [
    'edit(@g @out)',
    'edit(@out @g)',
    'let alias = @out; edit(@g @alias)',
    'let alias = @g; edit(@alias @out)',
    'let f = @edit; f(@out @g)',
    'defer edit(@g @out)',
    'let f = ($capture @out) => edit(@g @out); f()',
    'let old = out; out = old; edit(@g @out)',
    'out.extend(out); edit(@g @out)',
    'let other:array<int64> = []; [other out] = [out other]; edit(@g @out)',
])
def test_same_borrow(compiler, tmp_path, call):
    source = f'''
let g:array<int64> = []
edit = (@x:array<int64> @y:array<int64>) => {{ x.push(1); y.push(2) }}
forward = (@out:array<int64>) => {{ {call} }}
main = () => forward(@g)
'''
    rejected(compiler, tmp_path, source, OVERLAP)


@pytest.mark.parametrize('root,initial,place,part', [
    ('array<array<int64>>', '[[7]]', '[0]', 'array<int64>'),
    ('array<int64>', '[7]', '[0]', 'int64'),
    ('array<Row>', '[Row[[7]]]', '[0].items', 'array<int64>'),
    ('Row', 'Row[[7]]', '.items', 'array<int64>'),
    ('array<Row>', '[Row[[7]]]', '[0].items[0]', 'int64'),
])
@pytest.mark.parametrize('reverse', [False, True])
def test_borrowed_part_of_global(compiler, tmp_path, root, initial, place, part, reverse):
    a, b = ('@out', '@g') if reverse else ('@g', '@out')
    first, second = (part, root) if reverse else (root, part)
    source = f'''
Row:type = [items:array<int64>]
let g:{root} = {initial}
edit = (@x:{first} @y:{second}) => {{ printl(x y) }}
forward = (@out:{part}) => edit({a} {b})
main = () => forward(@g{place})
'''
    rejected(compiler, tmp_path, source, OVERLAP)


def test_captured_parent(compiler, tmp_path):
    rejected(compiler, tmp_path, '''
edit = (@a:array<array<int64>> @b:array<int64>) => { a.clear(); b.push(0) }
main = () => {
    let rows:array<array<int64>> = [[1]]
    let f = ($capture @rows @row:array<int64>) => edit(@rows @row)
    f(@rows[0])
}
''', OVERLAP)


def test_field_parent_after_alias_resolution(compiler, tmp_path):
    src = (CASES / 'nested.dewy').read_text()
    src = src.replace('edit(@rows @out)', '{ let ref = @rows; edit(@ref @out) }')
    rejected(compiler, tmp_path, src, OVERLAP)
