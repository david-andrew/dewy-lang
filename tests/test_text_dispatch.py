"""String-guard implications in facts_conditions and literal arms in facts_capture."""

import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize(('setup', 'write'), [
    ('', 'let alias = @d; alias = 0'),
    ('', 'zero(@d)'),
    ('let fn:(@v:int:>void) = @zero', 'fn(@d)'),
    ('let erase = ($capture @d):>void => { d = 0 }', 'erase()'),
    ('let erase = ($capture @d):>void => { d = 0 }; let fn = @erase', 'fn()'),
    ('', '[d _] = [0 1]'),
    ('', '{ defer zero(@d) }'),
    ('', 'd = 1; let saved = d; d = saved - 1'),
    ('', 'zero_after(d @d)'),
])
def test_dispatch_after_divisor_write(compiler, tmp_path, setup, write):
    source = f'''zero = (@v:int):>void => {{ v = 0 }}
zero_after = (ignored:int @v:int):>void => {{ v = ignored - ignored }}
apply = (op:string d:int):>int => {{
    {setup}
    if d =? 0 and (op =? "/" or op =? "%") return 0
    {write}
    return match op {{ "/" => 8 // d "%" => 8 % d _ => 0 }}
}}
printl(apply("/" 1))
'''
    reject(compiler, tmp_path, source)


@pytest.mark.parametrize('write', [
    'loop @v in values { v = 0 }',
    'values.clear(); values.extend(values)',
])
def test_dispatch_with_changed_array(compiler, tmp_path, write):
    source = f'''apply = (op:string @values:array<int>):>int => {{
    if (values.get(0) ?? 0) =? 0 and (op =? "/" or op =? "%") return 0
    {write}
    return match op {{ "/" => 8 // (values.get(0) ?? 0) _ => 0 }}
}}
let values:array<int> = [2]
printl(apply("/" @values))
'''
    reject(compiler, tmp_path, source)


def test_dispatch_after_global_write(compiler, tmp_path):
    reject(compiler, tmp_path, '''let divisor:int = 2
reset = ():>int => { divisor = 0; 8 }
apply = (op:string):>int => {
    if divisor =? 0 and (op =? "/" or op =? "%") return 0
    let numerator = reset()
    return match op { "/" => numerator // divisor _ => 0 }
}
printl(apply("/"))
''')


def reject(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    assert 'divisor is' in result.stderr, result.stderr
