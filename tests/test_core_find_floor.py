"""facts_capture: a found `text.find(part start) ?? -1` is `>= start` once the result is not -1.

`??` on `int64 | Missing` lowers to an integer choice whose fallback arm is a constant.
fc_selected_floor keeps each lower bound the found arm holds against a value that
survives the join as `(r != c) => (r >= t)`, so a later `r <? 0`, `r =? -1` or
`r not=? -1` guard recovers `r >= start`. Every write to the result or to the start
after the search, and every fallback or guard that leaves c possible, still rejects.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

HEAD = '''clear = (@x:int64):>void => {x = 0}
bump = (@x:int):>void => {x += 2}
f = (text:string i:int n:int j:int64):>string => {
    if i <? 0 or i >=? text.length {return ""}
'''
TAIL = '''}
main = () => {
    printl(f("a*b*c" 1 0 0))
    printl(f("a*b" 2 1 0))
}
'''
SEARCH = '    let r = text.find("*" i + 1) ?? -1\n    if r <? 0 {return ""}\n'
CHECK = '    if i <? 0 or i >=? text.length {return ""}\n    text[i + 1..r)\n'

ACCEPT = {
    'lt0': SEARCH + CHECK,
    'eq_minus_one': '    let r = text.find("*" i + 1) ?? -1\n    if r =? -1 {return ""}\n    text[i + 1..r)\n',
    'ge0_arm': '    let r = text.find("*" i + 1) ?? -1\n    if r >=? 0 {text[i + 1..r)} else {""}\n',
    'ne_minus_one': '    let r = text.find("*" i + 1) ?? -1\n    if r not=? -1 {return text[i + 1..r)}\n    ""\n',
    'start_variable': '    let p = i + 1\n    let r = text.find("*" p) ?? -1\n    if r <? 0 {return ""}\n    text[p..r)\n',
    'other_negative': '    let r = text.find("*" i + 1) ?? -5\n    if r <? 0 {return ""}\n    text[i + 1..r)\n',
    'copied': SEARCH + '    let s = r\n    text[i + 1..s)\n',
    'plain_if': '    let r = if j >=? i + 1 and j <=? text.length {j} else {-1}\n    if r <? 0 {return ""}\n    text[i + 1..r)\n',
}

# Writes after the guard: each makes `r` 0 or moves `i` past the search's start.
WRITES = {
    'assign_r': 'r = 0',
    'compound_r': 'r -= 3',
    'ref_r': 'let ref = @r; ref = 0',
    'call_r': 'clear(@r)',
    'fnref_r': 'let g = @clear; g(@r)',
    'capture_r': 'let g = ($capture @r) => { r = 0 }; g()',
    'destructure_r': '[r j] = [0 j]',
    'branch_r': 'if n >? 0 {r = 0}',
    'assign_i': 'i = i + 2',
    'compound_i': 'i += 2',
    'ref_i': 'let ref = @i; ref += 2',
    'call_i': 'bump(@i)',
    'capture_i': 'let g = ($capture @i) => { i += 2 }; g()',
    'destructure_i': '[i n] = [i + 2 n]',
    'branch_i': 'if n >? 0 {i += 2}',
    'loop_i': 'loop k in [0..n) {i += 1}',
}

# The guard or the fallback leaves the fallback value possible, or the slice starts later.
OTHER = {
    'zero_fallback': '    let r = text.find("*" i + 1) ?? 0\n    if r <? 0 {return ""}\n    text[i + 1..r)\n',
    'weak_guard': '    let r = text.find("*" i + 1) ?? -1\n    if r <? -5 {return ""}\n    text[i + 1..r)\n',
    'no_guard': '    let r = text.find("*" i + 1) ?? -1\n    if r >? text.length {return ""}\n    text[i + 1..r)\n',
    'later_start': SEARCH + '    text[i + 2..r)\n',
    'no_start': '    let r = text.find("*") ?? -1\n    if r <? 0 {return ""}\n    text[i + 1..r)\n',
    'variable_fallback': '    let r = text.find("*" i + 1) ?? j\n    if r <? 0 {return ""}\n    text[i + 1..r)\n',
    'plain_if_constant_hit': '    let r = if j >=? i + 1 and j <=? text.length {j} else {0}\n    if r <? 0 {return ""}\n    text[i + 1..r)\n',
}


def program(body):
    return HEAD + body + TAIL


@pytest.mark.parametrize('write', sorted(WRITES))
def test_write_after_search_rejects(compiler, tmp_path, write):
    rejected(compiler, tmp_path, program(SEARCH + f'    {WRITES[write]}\n' + CHECK), 'in bounds: `text[')


@pytest.mark.parametrize('case', sorted(OTHER))
def test_fallback_still_possible_rejects(compiler, tmp_path, case):
    rejected(compiler, tmp_path, program(OTHER[case]), 'in bounds: `text[')


@pytest.mark.parametrize('case', sorted(ACCEPT))
def test_found_floor_builds(compiler, tmp_path, case):
    path = tmp_path / 'main.dewy'
    path.write_text(program(ACCEPT[case]))
    out = tmp_path / 'main'
    build = subprocess.run([compiler, '--internal-proof-check', 'build', path, '-o', out],
                           capture_output=True, text=True, timeout=patience(60))
    assert build.returncode == 0, build.stderr + build.stdout
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0 and 'proof violated' not in run.stdout + run.stderr, run.stderr
    assert run.stdout.splitlines()[0] == ('b' if case != 'plain_if' else ''), run.stdout
