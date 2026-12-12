"""literal_membership_matches and string_membership record the checked built-in call.
facts_lifecycle resets the indexes and discharges unreachable matches. string_domain_ops, facts_slice_prep and facts_capture validate its evaluated needle.
"""

import subprocess

import pytest

from tests.support import compiler  # noqa: F401


def reject(compiler, tmp_path, source):
    path = tmp_path / 'operators.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    assert 'match is not exhaustive' in result.stderr or 'has no arm for' in result.stderr, result.stderr


MATCH = 'match op { "+" => return 1; "-" => return 2 }'
HELPERS = '''replace = (@op:string):>void => { op = "*" }
later = (old:string @op:string):>void => { op = "*" }
'''


@pytest.mark.parametrize('change', [
    'op = "*"',
    'let alias = @op; alias = "*"',
    'replace(@op)',
    'later(op @op)',
    'let fn:(@s:string:>void) = @replace; fn(@op)',
    'let put = ($capture @op):>void => { op = "*" }; put()',
    'let put = ($capture @op):>void => { op = "*" }; let fn = @put; fn()',
    '[op _] = ["*" 0]',
    '{ defer replace(@op) }',
    'let copy = op; op = "*"; let old = copy',
    'let xs = [op]; loop @v in xs { v = "*" }; op = xs.get(0) ?? "*"',
    'let xs = ["*"]; xs.extend(xs); op = xs.get(1) ?? "*"',
])
def test_changed_needle(compiler, tmp_path, change):
    reject(compiler, tmp_path, HELPERS + f'''f = (op:string):>int => {{
    if op in? ["+" "-"] {{ {change}; {MATCH} }}
    return 0
}}
printl(f("+"))
''')


@pytest.mark.parametrize('guard', [
    'op in? ["+" "-" "*"]',
    'op in? ["+" other]',
    'not (op in? ["+" "-"])',
    'op in? ["+" "-"] or op.length <=? 1',
    'other in? ["+" "-"]',
    'op in? xs',
    'op in? ([] as array<string>)',
])
def test_incomplete_or_unrelated_guard(compiler, tmp_path, guard):
    reject(compiler, tmp_path, f'''f = (op:string other:string xs:array<string>):>int => {{
    if {guard} {{ {MATCH} }}
    return 0
}}
printl(f("*" "+" []))
''')


def test_global_write(compiler, tmp_path):
    reject(compiler, tmp_path, f'''let op:string = "+"
reset = ():>void => {{ op = "*" }}
f = ():>int => {{
    if op in? ["+" "-"] {{ reset(); {MATCH} }}
    return 0
}}
printl(f())
''')


def test_changed_needle_hover(tmp_path):
    from tests.support import ROOT
    from tests.test_diag_precond_escape import assert_case_hover

    case = ROOT / 'tests/cases/literal_membership_match/changed.dewy'
    assert_case_hover(tmp_path, case, 'match is not exhaustive')


def test_user_defined_contains(compiler, tmp_path):
    reject(compiler, tmp_path, '''contains = (_xs:array<string> _op:string):>bool => true
f = (op:string):>int => {
    if op in? ["+" "-"] {
        match op { "+" => return 1; "-" => return 2 }
    }
    return 0
}
printl(f("*"))
''')


def test_guard_exit_and_grouped_arms(compiler, tmp_path):
    path = tmp_path / 'classify.dewy'
    path.write_text('''f = (op:string):>int => {
    if not (op in? ["+" "-" "*" "+"]) return 0
    match op {
        "+" | "-" => 1
        "*" => 2
    }
}
main = () => printl([f("+") f("*") f("/")])
''')
    result = subprocess.run([compiler, 'run', path], text=True, capture_output=True, check=True)
    assert result.stdout == '[1 2 0]\n'


def test_saved_union_is_not_a_guard(compiler, tmp_path):
    reject(compiler, tmp_path, '''f = (op:string):>int => {
    let saved:bool|int = op in? ["+" "-"]
    printl(saved)
    match op { "+" => return 1; "-" => return 2 }
}
printl(f("*"))
''')
