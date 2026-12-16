"""Regression tests for Tier-1 local prover write invalidation across every
mutating path (array/string intrinsics, reassignments, helper calls, copied or
decremented indices, relational bounds, and impure boolean/loop conditions)."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

REJECTED = {
    'countdown_clear': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { a.clear(); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'countdown_pop': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { if a.length >? 0 a.pop(); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'countdown_pop_at': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { if a.length >? 0 a.pop(0); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'countdown_truncate': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { a.truncate(0); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'countdown_resize': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { a.resize(0); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'countdown_reassign': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { a = []; t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'countdown_string_reassign': (
        'g = (s:string):>int => {\n'
        '    let i = s.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { if s[i - 1] =? "a" t += 1; i -= 1 }\n'
        '        else { s = ""; t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g("abc")) }\n',
        5,
    ),
    'countdown_helper_call': (
        'wipe = (@a:array<int>) => { a.clear() }\n'
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { wipe(@a); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        6,
    ),
    'clear_then_let_copy': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    if i <=? 0 return 0\n'
        '    a.clear()\n'
        '    let j = i\n'
        '    a[j - 1]\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        6,
    ),
    'clear_then_delta_assign': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    if i <=? 0 return 0\n'
        '    a.clear()\n'
        '    i -= 1\n'
        '    a[i]\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        6,
    ),
    'clear_then_var_assign': (
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    if i <=? 0 return 0\n'
        '    a.clear()\n'
        '    let j = 0\n'
        '    j = i\n'
        '    a[j - 1]\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        7,
    ),
    'countdown_rel_clear': (
        'g = (a:array<int>):>int => {\n'
        '    let n = a.length\n'
        '    let i = n\n'
        '    let t = 0\n'
        '    loop i >? 0 {\n'
        '        if t >? 0 { t += a[i - 1]; i -= 1 }\n'
        '        else { a.clear(); t += 1 }\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        6,
    ),
    'and_impure_rhs_clear': (
        'wipe_ok = (@a:array<int>):>bool => { a.clear(); true }\n'
        'g = (a:array<int>):>int => {\n'
        '    let i = 0\n'
        '    if i <? a.length and wipe_ok(@a) return a[i]\n'
        '    0\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        4,
    ),
    'or_impure_rhs_clear': (
        'wipe_no = (@a:array<int>):>bool => { a.clear(); false }\n'
        'g = (a:array<int>):>int => {\n'
        '    let i = 0\n'
        '    if i >=? a.length or wipe_no(@a) return 0\n'
        '    a[i]\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        5,
    ),
    'while_impure_cond_clear': (
        'wipe_ok = (@a:array<int>):>bool => { a.clear(); true }\n'
        'g = (a:array<int>):>int => {\n'
        '    let i = a.length\n'
        '    let t = 0\n'
        '    loop i >? 0 and wipe_ok(@a) {\n'
        '        t += a[i - 1]\n'
        '        i -= 1\n'
        '    }\n'
        '    t\n'
        '}\n'
        'main = () => { printl(g([1 2 3])) }\n',
        6,
    ),
}


def run(compiler, tmp_path, source, *arguments):
    path = tmp_path / 'program.dewy'
    path.write_text(source)
    return subprocess.run(
        [compiler, *arguments, path.name],
        text=True,
        capture_output=True,
        timeout=patience(60),
        cwd=tmp_path,
    )


@pytest.mark.parametrize('name', sorted(REJECTED))
def test_tier1_write_invalidation(compiler, tmp_path, name):
    source, line = REJECTED[name]
    result = run(compiler, tmp_path, source, 'check')
    assert result.returncode != 0, result.stdout
    errors = [text for text in result.stderr.splitlines() if ': error: ' in text]
    assert errors and errors[0].startswith(f'program.dewy:{line}:'), result.stderr
