"""Scale relations on exact open products in facts_numeric.dewy."""

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_rosetta_facts_ranges import MUTATIONS, WHOLE_PROGRAMS, assert_index_rejected


OTHER_PRODUCTS = {
    'reassigned_operand': '''parent = (xs:array<int64> index:int64<(>=? 0)>):>void => {
    let i = index
    if 2*i+1 <? xs.length {
        i = xs.length
        printl(xs[2*i+1])
    }
}
main = () => parent([1 2 3] 0)
''',
    'wrapping': '''parent = (xs:array<int64> i:int64<overflow='wrap'>):>void => {
    if i <? 0 { return }
    if 2*i+1 <? xs.length { printl(xs[i]) }
}
main = () => parent([1] int64.max)
''',
    'negative': '''parent = (xs:array<int64> i:int64):>void => {
    if 2*i+1 <? xs.length { printl(xs[i]) }
}
main = () => parent([1] -1)
''',
    'zero_factor': '''parent = (xs:array<int64> i:int64<(>=? 0)>):>void => {
    if 0*i <? xs.length { printl(xs[i]) }
}
main = () => parent([1] int64.max)
''',
}


@pytest.mark.parametrize('name', [*MUTATIONS, *WHOLE_PROGRAMS, *OTHER_PRODUCTS])
def test_scale_does_not_bound_a_replacement_array(compiler, tmp_path, name):
    if name in MUTATIONS:
        preamble, update = MUTATIONS[name]
        update = update.replace('\n        ', '\n            ')
        source = f'''{preamble}
parent = (input:array<int64> i:int64<(>=? 0)>):>void => {{
    let xs = input
    if 2*i+1 <? xs.length {{
        {update}
        printl(xs[i])
    }}
}}
main = () => parent([1 2 3] 0)
'''
    elif name in OTHER_PRODUCTS:
        source = OTHER_PRODUCTS[name]
    elif name == 'empty_array':
        source = '''parent = (i:int64<(>=? 0)>):>void => {
    let xs:array<int64> = []
    if 2*i <=? xs.length { printl(xs[i]) }
}
main = () => parent(0)
'''
    elif name == 'inclusive_end':
        source = '''parent = (values:array<int64> i:int64<(>=? 0)>):>void => {
    if 2*i <=? values.length { printl(values[i]) }
}
main = () => parent([] 0)
'''
    else:
        source = (WHOLE_PROGRAMS[name]
                  .replace('main = () => {', 'parent = (i:int64<(>=? 0)>):>void => {')
                  .replace('loop i in [0..rows[0].length) {', 'if 2*i+1 <? rows[0].length {')
                  .replace('loop i in [0..values.length) {', 'if 2*i+1 <? values.length {'))
        source += '\nmain = () => parent(0)\n'
    assert_index_rejected(compiler, tmp_path, name, source)
