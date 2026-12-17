"""facts_routes and facts_preconds infer strict indices against entry counts."""

from pathlib import Path
import subprocess
import time

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


def reject(compiler, tmp_path, source, message):
    program = tmp_path / 'bad.dewy'
    program.write_text(source)
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True,
                            timeout=patience(30))
    assert result.returncode != 0 and message in result.stderr, result.stderr or source


@pytest.mark.parametrize('w,h,count', [(0, 2, '2 <? width'), (-2, 2, '2 <? width'),
                                        (2, 2, '2 <? width'), (3, 1, '1 <? height'),
                                        (3, 0, '1 <? height')])
def test_grid_preconditions_enforced_at_every_call(compiler, tmp_path, w, h, count):
    src = (Path(__file__).parent / 'cases/grid_preconditions/counts.dewy').read_text()
    src = src.replace('printl(second(2))', f'printl(paint({w} {h}))')
    reject(compiler, tmp_path, src, f'cannot prove precondition `{count}` for call to `paint`')


WRITES = {
    'replace': 'xs = []',
    'clear': 'xs.clear()',
    'callee': 'clear_all(@xs)',
    'later argument': 'later(xs @xs)',
    'captured': 'let f = ($capture @xs):>void => { xs = [] }\n    f()',
    'function value': 'invoke(($capture @xs):>void => { xs.clear() })',
    'unpack': 'let y = 0\n    [xs y] = [[] 1]',
    'copy between writes': 'xs.push(7)\n    let old = xs\n    xs = []',
    'defer': 'if n >? 0 { defer { xs.clear() } }',
    'self extend': 'xs.clear()\n    xs.extend(xs)',
    'conditional': 'if n >? 1 { xs = [1] }',
}


@pytest.mark.parametrize('write', WRITES.values(), ids=WRITES.keys())
def test_grid_preconditions_drop_changed_lengths(compiler, tmp_path, write):
    reject(compiler, tmp_path, f'''
clear_all = (@a:array<int>):>void => {{ a.clear() }}
later = (old:array<int> @a:array<int>):>void => {{ a = [] }}
invoke = (f:(():>void)):>void => {{ f() }}
store = (n:int) => {{
    let xs:array<int> = fill(0 n)
    {write}
    xs[1] = 7
    xs
}}
main = () => printl(store(3))
''', 'in bounds:')


@pytest.mark.parametrize('write', [
    'loop @row in grid { row.clear() }',
    'grid[0] = []',
    'grid[0].clear()',
])
def test_grid_preconditions_drop_changed_row_sizes(compiler, tmp_path, write):
    reject(compiler, tmp_path, f'''
store = (n:int) => {{
    let grid:array<array<int>> = [loop _ in [0..n) fill(0 n)]
    {write}
    grid[0][1] = 7
    grid
}}
main = () => printl(store(3))
''', 'in bounds:')


def test_grid_preconditions_global_write(compiler, tmp_path):
    reject(compiler, tmp_path, '''
let xs:array<int> = []
touch = ():>int => { xs = []; 1 }
store = (n:int) => {
    xs = fill(0 n)
    let value = touch()
    xs[1] = value
}
main = () => store(3)
''', 'in bounds:')


def test_grid_preconditions_hover(compiler, tmp_path):
    text = (Path(__file__).parent / 'cases/grid_preconditions/counts.dewy').read_text()
    program = tmp_path / 'paint.dewy'
    program.write_text(text)
    uri = program.as_uri()
    client = Client(compiler, tmp_path)
    try:
        diagnostics = client.set_text(uri, text, 1)
        assert not [d for d in diagnostics if d['severity'] == 1], diagnostics
        # Allow the editor’s deferred fact pass to publish the inferred requirements.
        time.sleep(0.7)
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': uri}, 'position': {'line': 1, 'character': 1}})
    finally:
        client.close()
    assert '1 <? height' in str(hover) and '2 <? width' in str(hover), hover


@pytest.mark.parametrize('n,i', [(0, 0), (3, -1), (3, 3), (-1, 1)])
def test_grid_preconditions_strict_index(compiler, tmp_path, n, i):
    source = (Path(__file__).parent / 'cases/grid_preconditions/store.dewy').read_text()
    reject(compiler, tmp_path, source.replace('write(2 0)', f'write({n} {i})'),
           'cannot prove precondition')


def test_grid_preconditions_count_changed_before_allocation(compiler, tmp_path):
    reject(compiler, tmp_path, '''
zero = (@x:int) => { x = 0 }
store = (n:int) => {
    let size = n
    zero(@size)
    let xs = fill(0 size)
    xs[1] = 7
    xs
}
main = () => printl(store(3))
''', 'in bounds:')


def test_grid_preconditions_inclusive_range_has_no_extra_slot(compiler, tmp_path):
    reject(compiler, tmp_path, '''
store = (n:int) => {
    let xs = [loop _ in [0..n] 0]
    xs[n + 1] = 7
    xs
}
main = () => printl(store(3))
''', 'in bounds:')
