"""facts_lent_fields, facts_forgets and facts_summaries verify a lower bound on all exits."""
import subprocess

import pytest

from tests.support import case_source, compiler, patience  # noqa: F401


WRITES = [
    'let alias = @path; alias.clear()',
    'let a = path; let f = ($capture a):>array<int> => { a.clear(); a }; path = f()',
    'let a = path; let f = ($capture @a):>void => { a.clear() }; f(); path = a',
    'let f = @erase; f(@path)',
    'let i = 7; [path i] = [[] 8]',
    'erase(@path)',
    'let rows = [path]; loop @r in rows { r.clear() }; path = rows[0]',
    'let saved = path; path.push(1); path = saved; path.clear()',
    'path.extend(path); path.clear()',
    'late(depth @path)',
    'path = from_global()',
    'path = []',
    'loop i in [0..0] { path.clear() }',
]


def reject(compiler, tmp_path, source, line):
    p = tmp_path / 'visit.dewy'
    p.write_text(source)
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    assert result.returncode and 'error:' in result.stderr and line in result.stderr, result.stderr


@pytest.mark.parametrize('write', WRITES)
def test_shrinking_exit(compiler, tmp_path, write):
    source = '''
erase = (@a:array<int>):>void => { a.clear() }
late = (_n:int @a:array<int>):>void => { erase(@a) }
let spare = [1]
from_global = ():>array<int> => { spare.clear(); spare }
''' + case_source('growing_stack/visit')
    source = source.replace('if depth >? 0 {', f'if depth <? 0 {{ {write}\n return true }}\n        if depth >? 0 {{')
    reject(compiler, tmp_path, source, 'path.pop()')


@pytest.mark.parametrize('operation', [
    '$assert path.length =? before',
    'printl(path[path.length])',
])
def test_growth_gives_no_upper_bound(compiler, tmp_path, operation):
    source = case_source('growing_stack/visit').replace('if not visit(depth - 1 fail) return false',
        f'let before = path.length\n            let ok = visit(depth - 1 fail)\n            {operation}\n            if not ok return false')
    reject(compiler, tmp_path, source, operation)


def test_revisit_first_body_with_weaker_assumption(compiler, tmp_path):
    # The clear is unreachable only under the discarded equality assumption.
    reject(compiler, tmp_path, '''
State:type = [path:array<int>]
walk = (@s:State n:int):>void => {
    let before = s.path.length
    step(@s n)
    if s.path.length not=? before { s.path.clear() }
}
step = (@s:State n:int):>void => {
    if n =? 0 { s.path.push(n); return }
    walk(@s n-1)
}
run = (n:int) => {
    let s = State[[1]]
    walk(@s n)
    printl(s.path.pop())
}
run(0)
''', 's.path.pop()')


def test_deferred_shrink(compiler, tmp_path):
    reject(compiler, tmp_path, """
State:type = [path:array<int>]
walk = (@s:State depth:int):>bool => {
    s.path.push(depth)
    if depth =? 0 return false
    if depth <? 0 { defer { s.path.clear() }
        return true }
    if not walk(@s depth - 1) return false
    s.path.pop();
    true
}
let s = State[[]]
printl(walk(@s 3))
""", 's.path.pop()')
