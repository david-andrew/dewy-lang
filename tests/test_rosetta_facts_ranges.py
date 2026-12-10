"""Ranges in facts_ranges.dewy and facts_elements.dewy never bound a replacement array."""

import re
import subprocess

import pytest

from tests.support import compiler, patience  # noqa: F401


MUTATIONS = {
    'borrow': ('', 'let borrowed = @xs\n        borrowed.clear()'),
    'private_capture': ('', 'let shrink = ($capture xs):>array<int64> => { xs.clear(); xs }\n        xs = shrink()'),
    'shared_capture': ('', 'let shrink = ($capture @xs):>void => xs.clear()\n        shrink()'),
    'function_value': (
        'clear_array = (@values:array<int64>):>void => values.clear()',
        'let shrink:<(@values:array<int64>):>void> = @clear_array\n        shrink(@xs)',
    ),
    'unpack': ('', 'let empty:array<int64> = []\n        let unused = 0\n        [xs unused] = [empty 1]'),
    'callee': ('empty = (values:array<int64>):>array<int64> => values[0..0)', 'xs = empty(xs)'),
    'defer': ('', 'if true { defer xs.clear() }'),
    'copy_between_writes': ('', 'xs.push(3)\n        let copy = xs\n        xs = []\n        let short = copy[0..0)\n        xs = short'),
    'self_extend': ('', 'xs = []\n        xs.extend(xs)'),
    'later_argument': ('clear_array = (unused:int64 @values:array<int64>):>void => values.clear()',
                       'clear_array(0 @xs)'),
}

WHOLE_PROGRAMS = {
    'place_loop': '''
main = () => {
    let rows:array<array<int64>> = [[1 2]]
    loop i in [0..rows[0].length) {
        loop @row in rows { row.clear() }
        printl(rows[0][i])
    }
}
''',
    'global_call': '''
let values:array<int64> = [1 2]
quiet = ():>int64 => { values.clear(); 0 }
main = () => {
    loop i in [0..values.length) {
        let ignored = quiet()
        printl(values[i])
    }
}
''',
    'empty_array': '''
main = () => {
    let values:array<int64> = []
    loop i in [0..1) { printl(values[i]) }
}
''',
    'inclusive_end': '''
main = () => {
    let values:array<int64> = [1 2]
    loop i in [0..values.length] { printl(values[i]) }
}
''',
}


@pytest.mark.parametrize('name', [*MUTATIONS, *WHOLE_PROGRAMS])
@pytest.mark.parametrize('range_start', ['0..', '0,1..'], ids=['unit', 'stepped'])
def test_range_endpoint_does_not_prove_current_array_bounds(compiler, tmp_path, name, range_start):
    if name in MUTATIONS:
        preamble, update = MUTATIONS[name]
        source = f'''{preamble}
main = () => {{
    let xs:array<int64> = [1 2]
    loop i in [0..xs.length) {{
        {update}
        printl(xs[i])
    }}
}}
'''
    else:
        source = WHOLE_PROGRAMS[name]
    source = source.replace('loop i in [0..', f'loop i in [{range_start}')
    assert_index_rejected(compiler, tmp_path, name, source)


def assert_index_rejected(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(10))
    assert result.returncode != 0, result.stdout
    assert re.search(r'out of bounds|index is (?:not )?in bounds', result.stderr), result.stderr
    assert 'printl(' in result.stderr, result.stderr
