"""Result projections in facts_numeric.dewy, facts_library.dewy and facts_capture.dewy."""

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_rosetta_facts_ranges import MUTATIONS, WHOLE_PROGRAMS, assert_index_rejected


OTHER_RESULTS = {
    'reassigned_result': '''main = () => {
    let xs:array<int64> = [1 2]
    let parts = 17.divmod(xs.length)
    let remainder = @parts.remainder
    remainder = xs.length
    printl(xs[parts.remainder])
}
''',
    'quotient': '''main = () => {
    let xs:array<int64> = [1 2]
    let parts = 17.divmod(xs.length)
    printl(xs[parts.quotient])
}
''',
    'negative_divisor': '''main = () => {
    let xs:array<int64> = [1 2]
    let parts = 17.divmod(-xs.length)
    printl(xs[parts.remainder])
}
''',
    'unrelated_divmod': '''Number:type = [value:int]
divmod = (n:Number d:int):>[quotient:int remainder:int] => [quotient=0 remainder=d]
main = () => {
    let xs:array<int64> = [1 2]
    let parts = Number[17].divmod(xs.length)
    printl(xs[parts.remainder])
}
''',
}


@pytest.mark.parametrize('name', [*MUTATIONS, *WHOLE_PROGRAMS, *OTHER_RESULTS])
def test_divmod_bound_is_for_the_evaluated_divisor(compiler, tmp_path, name):
    if name in MUTATIONS:
        preamble, update = MUTATIONS[name]
        source = f'''{preamble}
main = () => {{
    let xs:array<int64> = [1 2]
    let i = 17.divmod(xs.length).remainder
    {update}
    printl(xs[i])
}}
'''
    elif name in OTHER_RESULTS:
        source = OTHER_RESULTS[name]
    elif name == 'empty_array':
        source = '''main = () => {
    let xs:array<int64> = []
    printl(xs[17.divmod(1).remainder])
}
'''
    elif name == 'inclusive_end':
        source = '''main = () => {
    let xs:array<int64> = [1 2]
    printl(xs[17.divmod(xs.length+1).remainder])
}
'''
    else:
        source = (WHOLE_PROGRAMS[name]
                  .replace('loop i in [0..rows[0].length) {',
                           'if rows[0].length >? 0 {\n        let i = 17.divmod(rows[0].length).remainder')
                  .replace('loop i in [0..values.length) {',
                           'if values.length >? 0 {\n        let i = 17.divmod(values.length).remainder'))
    assert_index_rejected(compiler, tmp_path, name, source)
