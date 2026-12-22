"""facts_text, facts_compare: a text slice's length is `hi - lo`, so a bound on it bounds the text.

fact_string_slice names the slice as the origin of its fresh length difference, and
fact_sum_narrow treats it as an exact difference, as a written `a - b`: once
`text[i..].startswith("**")` holds (two graphemes at least), or `text[i..].length >=? 2`,
`i + 2 <=? text.length` follows. A write to `i` or to `text`, a shorter prefix, the false
branch or another text's slice still rejects.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

HEAD = '''bump = (@x:int):>void => {x += 3}
shrink = (@t:string):>void => {t = "z"}
f = (text:string other:string i:int n:int):>string => {
    if i <? 0 or i >=? text.length or i >=? other.length {return ""}
'''
TAIL = '''}
main = () => {
    printl(f("a**b" "a**b" 1 0))
    printl(f("ab" "ab" 1 1))
}
'''
TEST = '    if text[i..].startswith("**") {\n'
USE = '        if i <? 0 or i >? text.length {return ""}\n        return text[i + 2..]\n    }\n    ""\n'

ACCEPT = {
    'startswith': TEST + USE,
    'endswith': '    if text[i..].endswith("**") {\n' + USE,
    'length_test': '    let rest = text[i..]\n    if rest.length >=? 2 {\n' + USE,
    'find_after': '    if text[i..].startswith("**") {\n        let close = text.find("**" i + 2) ?? -1\n'
                  '        if close <? 0 {return ""}\n        return text[i + 2..close)\n    }\n    ""\n',
    'three': '    if text[i..].startswith("**") and text[i..].startswith("***") {\n'
             '        if i <? 0 {return ""}\n        return text[i + 3..]\n    }\n    ""\n',
}

# Writes between the test and the use.
WRITES = {
    'assign_i': 'i = i + 3',
    'compound_i': 'i += 3',
    'ref_i': 'let ref = @i; ref += 3',
    'call_i': 'bump(@i)',
    'capture_i': 'let g = ($capture @i) => { i += 3 }; g()',
    'destructure_i': '[i n] = [i + 3 n]',
    'branch_i': 'if n >? 0 {i += 3}',
    'loop_i': 'loop k in [0..n) {i += 1}',
    'assign_text': 'text = "z"',
    'ref_text': 'let ref = @text; ref = "z"',
    'call_text': 'shrink(@text)',
    'branch_text': 'if n >? 0 {text = "z"}',
}

OTHER = {
    'shorter_prefix': '    if text[i..].startswith("*") {\n' + USE,
    'false_branch': '    if not text[i..].startswith("**") {\n' + USE,
    'other_text': '    if other[i..].startswith("**") {\n' + USE,
    'later_start': '    if text[i + 1..].startswith("*") {\n' + USE.replace('i + 2', 'i + 3'),
    'empty_prefix': '    if text[i..].startswith("") {\n' + USE,
}


def program(body):
    return HEAD + body + TAIL


@pytest.mark.parametrize('write', sorted(WRITES))
def test_write_after_test_rejects(compiler, tmp_path, write):
    body = TEST + f'        {WRITES[write]}\n' + USE
    rejected(compiler, tmp_path, program(body), 'in bounds: `text[i + 2..]`')


@pytest.mark.parametrize('case', sorted(OTHER))
def test_bound_not_shown_rejects(compiler, tmp_path, case):
    rejected(compiler, tmp_path, program(OTHER[case]), 'in bounds: `text[i + ')


@pytest.mark.parametrize('case', sorted(ACCEPT))
def test_slice_floor_builds(compiler, tmp_path, case):
    path = tmp_path / 'main.dewy'
    path.write_text(program(ACCEPT[case]))
    out = tmp_path / 'main'
    build = subprocess.run([compiler, '--internal-proof-check', 'build', path, '-o', out],
                           capture_output=True, text=True, timeout=patience(60))
    assert build.returncode == 0, build.stderr + build.stdout
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0 and 'proof violated' not in run.stdout + run.stderr, run.stderr
