"""facts_slice_prep demands the returned local; facts_loops verifies its length bound."""

import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize('write', [
    'left = xs.length',
    'let alias = @left; alias = xs.length',
    '[left _] = [xs.length 0]',
    'replace(@left xs.length)',
    'after(left @left xs.length)',
    'let fn:((@v:int64 x:int64):>void) = @replace; fn(@left xs.length)',
    'let hi = xs.length; let put = ($capture @left $capture hi):>void => { left = hi }; put()',
    'let hi = xs.length; let put = ($capture @left $capture hi):>void => { left = hi }; let fn = @put; fn()',
    'deferred(@left xs.length)',
    'let copy = xs.length; left = 0; left = copy',
    'xs.clear()',
    'xs.clear(); xs.extend(xs)',
    'let hi = xs.length; let ns = [left]; loop @v in ns { v = hi }; left = ns.get(0) ?? hi',
    'left = hidden(xs.length)',
])
def test_backedge_must_preserve_both_operands(compiler, tmp_path, write):
    source = f'''let stored:int64 = 0
hidden = (x:int64):>int64 => {{ stored = x; stored }}
replace = (@v:int64 x:int64):>void => {{ v = x }}
after = (_first:int64 @v:int64 x:int64):>void => {{ v = x }}
deferred = (@v:int64 x:int64):>void => {{ defer replace(@v x) }}
append = (@xs:array<int64>):>addr<(<? xs.length)> => {{
    let id = xs.length
    xs.push(0)
    return id
}}
choose = (@xs:array<int64> count:int):>addr<(<? xs.length)> => {{
    let left:int64 = append(@xs)
    let more = count
    loop true {{
        if more <=? 0 return left
        {write}
        more -= 1
    }}
}}
let xs:array<int64> = [1]
printl(choose(@xs 1))
'''
    path = tmp_path / 'backedge.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    assert 'cannot prove refinement' in result.stderr, result.stderr
