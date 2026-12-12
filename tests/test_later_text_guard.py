"""facts_conditions and proof_ops use the captured text on a later if."""

import subprocess

import pytest

from tests.support import compiler  # noqa: F401


def check_rejected(compiler, tmp_path, source):
    path = tmp_path / 'later.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert run.returncode == 1, run.stderr
    assert 'divisor is' in run.stderr, run.stderr


@pytest.mark.parametrize('write', [
    'let alias = @d; alias = 0',
    'zero(@d)',
    'let fn:(@v:int:>void) = @zero; fn(@d)',
    'let erase = ($capture @d):>void => { d = 0 }; erase()',
    'let erase = ($capture @d):>void => { d = 0 }; let fn = @erase; fn()',
    '[d _] = [0 1]',
    '{ defer zero(@d) }',
    'd = 1; let copy = d; d = copy - 1',
    'after(d @d)',
    'op = "/"',
])
def test_changed_operand(compiler, tmp_path, write):
    check_rejected(compiler, tmp_path, f'''zero = (@v:int):>void => {{ v = 0 }}
after = (first:int @second:int):>void => {{ second = first - first }}
f = (op:string d:int):>int => {{
    if (op =? "/" or op =? "%") and d =? 0 return 0
    {write}
    if op =? "/" return 8 // d
    return 0
}}
printl(f("?" 0))
''')


@pytest.mark.parametrize('write', ['loop @v in xs { v = 0 }',
                                   'xs.clear(); xs.extend(xs)'])
def test_array_write(compiler, tmp_path, write):
    check_rejected(compiler, tmp_path, f'''f = (op:string @xs:array<int>):>int => {{
    if (op =? "/" or op =? "%") and (xs.get(0) ?? 0) =? 0 return 0
    {write}
    if op =? "/" return 8 // (xs.get(0) ?? 0)
    return 0
}}
let xs:array<int> = [2]
printl(f("/" @xs))
''')


def test_global_call(compiler, tmp_path):
    check_rejected(compiler, tmp_path, '''let d:int = 2
reset = ():>int => { d = 0; 8 }
f = (op:string):>int => {
    if (op =? "/" or op =? "%") and d =? 0 return 0
    if op =? "/" return reset() // d
    return 0
}
printl(f("/"))
''')


def test_inclusive_bound(compiler, tmp_path):
    check_rejected(compiler, tmp_path, '''f = (op:string d:int):>int => {
    if (op =? "/" or op =? "%") and d <? 0 return 0
    if op =? "/" return 8 // d
    return 0
}
printl(f("/" 0))
''')
