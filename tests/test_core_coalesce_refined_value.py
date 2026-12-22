"""facts_maps projects only on presence. checker_optional joins both arms. witness_ops locates the receiving dict."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401
from tests.waiting import patience


BAD = '''main = () => {
    let price:rational = 5/2
    let d:dict<string int<(>? 0)>> = []
    d["a"] = d.get("a") ?? 0
    printl"{d} {price}"
}
'''


@pytest.mark.parametrize(('source', 'line'), [
    (BAD, 3),
    ('''bad = (@d:dict<string int<(>? 0)>>):>void => {
    d["a"] = d.get("a") ?? 0
}
''' + BAD.replace('d["a"] = d.get("a") ?? 0', 'bad(@d)'), 1),
    (BAD.replace('d["a"] =', 'let n:int<(>? 0)> ='), 4),
])
def test_coalesce_contract(compiler, tmp_path, source, line):
    path = tmp_path / 'coalesce.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'cannot prove refinement' in text, text
    note = next(line for line in text.splitlines() if 'contract is declared here' in line)
    assert f'coalesce.dewy:{line}:' in note and 'rational.dewy' not in text, text


def test_coalesce_diagnostic_reaches_editor(client, tmp_path):
    found = messages(client, tmp_path, BAD, later=True)
    assert any('cannot prove refinement' in m and '`(d.get("a") ?? 0)` could be 0' in m
               and 'rational.dewy' not in m for m in found), found


@pytest.mark.parametrize('change', [
    'empty', 'inclusive', 'fallback_write', 'data.clear()', 'empty_out(@data)',
    'let f = @empty_out; f(@data)',
    'let f = ($capture @data) => { data.clear() }; f()',
    '{ defer empty_out(@data) }',
    'let copy = data; copy.clear(); data = copy',
    'let copy:array<int64> = []; [data copy] = [copy data]',
    'data.clear(); data.extend(data)',
    'later(0 @data)',
    'loop @x in data { x = 0 }; data.clear()',
    'global',
])
def test_coalesce_bound_needs_both_arms(compiler, tmp_path, change):
    binding = 'let data = src'
    actual = "[]" if change == "empty" else "[2]"
    guard = 'if n =? 0 return 0'
    fallback = '0'
    if change == 'empty':
        guard = change = ''
    elif change == 'inclusive':
        fallback, change = 'n', ''
    elif change == 'fallback_write':
        fallback, change = 'reset(@data)', ''
    elif change == 'global':
        binding, change = '', 'mutate()'
    path = tmp_path / 'bounds.dewy'
    path.write_text(f'''
let data:array<int64> = [1]
empty_out = (@xs:array<int64>):>void => {{ xs.clear() }}
later = (_:int64 @xs:array<int64>):>void => {{ empty_out(@xs) }}
reset = (@xs:array<int64>):>int64 => {{ empty_out(@xs); 0 }}
mutate = ():>void => {{ empty_out(@data) }}
read = (src:array<int64> key:string):>int64 => {{
    {binding}
    const n = data.length
    {guard}
    let d:dict<string addr<(<? n)>> = []
    loop i in [0..n) d["x"] = i
    let pos = d.get(key) ?? {fallback}
    {change}
    data[pos]
}}
main = () => printl(read({actual} "missing"))
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and 'error:' in text and 'data[pos]' in text, text
