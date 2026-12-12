"""Threshold widening in facts_loops must cover entry and every continuing path."""

import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize('write', [
    'value = high',
    'let alias = @value; alias = high',
    '[value _] = [high 0]',
    'replace(@value high)',
    'later(value @value high)',
    'let fn:((@x:int64 v:int64):>void) = @replace; fn(@value high)',
    'let put = ($capture @value $capture high):>void => { value = high }; put()',
    'let put = ($capture @value $capture high):>void => { value = high }; let fn = @put; fn()',
    '{ defer replace(@value high) }',
    'value = 1; let copy = high; value = copy',
    'let xs = [value]; loop @v in xs { v = high }; value = xs.get(0) ?? high',
    'let xs = [high]; xs.extend(xs); value = xs.get(1) ?? high',
    'let xs:array<int64> = []; value = xs.get(0) ?? high',
    'value = hidden(high)',
])
def test_write_after_guard(compiler, tmp_path, write):
    source = f'''let stored:int64 = 0
hidden = (v:int64):>int64 => {{ stored = v; stored }}
replace = (@x:int64 v:int64):>void => {{ x = v }}
later = (_ignored:int64 @x:int64 v:int64):>void => {{ x = v }}
decode = (digits:array<uint8> high:int64):>int64 => {{
    let value:int64 = 0
    loop digit in digits {{
        value = 10*value + (digit as int64)
        if value >? 1024 return 0
        if digit =? 1 {{ {write}; continue }}
    }}
    return value
}}
printl(decode([1 1] int64.max))
'''
    reject(compiler, tmp_path, source)


def test_inclusive_upper_bound(compiler, tmp_path):
    reject(compiler, tmp_path, '''f = (digits:array<uint8>):>int64 => {
    let value:int64 = 0
    loop d in digits {
        value = 10*value + (d as int64)
        if value >? 922337203685477580 return 0
    }
    return value
}
printl(f([1 2]))
''')


def reject(compiler, tmp_path, source):
    path = tmp_path / 'decode.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert run.returncode == 1, run.stderr
    assert 'fits in int64' in run.stderr, run.stderr
