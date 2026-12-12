"""checks_value_hooks marks the sole output for checker_literals to type at its read."""

import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize('output', [
    'id + 1',
    '{ id = 8; id }',
    '{ let saved = id; id = saved + 8; id }',
    '{ let alias = @id; alias = 8; id }',
    '{ [id _] = [8 0]; id }',
    '{ erase(@id); id }',
    '{ after(id @id); id }',
    '{ let fn:(@x:int64:>void) = @erase; fn(@id); id }',
    '{ let change = ($capture @id):>void => { id = 8 }; change(); id }',
    '{ let change = ($capture @id):>void => { id = 8 }; let fn = @change; fn(); id }',
    '{ { defer erase(@id) }; id }',
])
def test_transformed_element(compiler, tmp_path, output):
    source = f'''Id:type = int64<n => 0 <=? n <? 8>
erase = (@x:int64):>void => {{ x = 8 }}
after = (_first:int64 @second:int64):>void => {{ second = 8 }}
use = (values:array<Id>):>void => printl(values)
f = (xs:array<Id>) => {{
    let result = [loop id in xs if id not=? 0 {output}]
    use(result)
}}
f([7])
'''
    path = tmp_path / 'changed.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert run.returncode == 1, run.stderr
    assert any(text in run.stderr for text in ('expects array<', 'cannot prove refinement',
                                               'mutable refinement access requires an equivalent storage contract')), run.stderr


@pytest.mark.parametrize('write', [
    'result.push(8)',
    'loop @v in result { v = 8 }',
    'result.extend(result); result.push(8)',
    'result.clear(); result.push(8)',
    'result.push(bad())',
])
def test_filtered_array_enforces_its_inferred_type(compiler, tmp_path, write):
    source = f'''Id:type = int64<n => 0 <=? n <? 8>
let next:int64 = 7
bad = ():>int64 => {{ next = 8; next }}
f = (xs:array<Id>) => {{
    let result = [loop id in xs if id not=? 0 id]
    {write}
    printl(result)
}}
f([7])
'''
    path = tmp_path / 'write.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert run.returncode == 1, run.stderr
    assert 'refinement' in run.stderr, run.stderr


def test_guard_that_replaces_the_iteration_value(compiler, tmp_path):
    source = '''Id:type = int64<n => 0 <=? n <? 8>
replace = (@v:int64):>bool => { v = 8; true }
consume = (xs:array<Id>) => printl(xs)
f = (xs:array<Id>) => {
    let selected = [loop v in xs if replace(@v) v]
    consume(selected)
}
f([1])
'''
    path = tmp_path / 'guard.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], text=True, capture_output=True)
    assert result.returncode == 1, result.stderr
    assert 'expects' in result.stderr or 'refin' in result.stderr, result.stderr


def test_text_iteration_keeps_ordinary_string_storage(compiler, tmp_path):
    path = tmp_path / 'graphemes.dewy'
    path.write_text('''let text = "a👍🏽b"
printl([loop c in text c].reversed.join(""))
printl([loop c in text if c not=? "b" c].join(""))
''')
    run = subprocess.run([compiler, 'run', path], capture_output=True, text=True, check=True)
    assert run.stdout == 'b👍🏽a\na👍🏽\n'
