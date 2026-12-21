"""After `eq = line.find("=")`, `line[eq + 1..]` keeps its check: a match can end inside the last
character, so `find` can give `line.length`. The error says so and names the guard that proves
it, `if eq + 1 <=? line.length` (compiler/witness_nodes.dewy wit_found_guard, from the locals
compiler/facts_text.dewy fact_note_found records in compiler/facts_capture.dewy fc_vardecl).
A start that is no found position of the sliced text keeps the plain help.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401

NOTE = 'note: `line.find` can give `line.length`, when the match ends inside the last character'

FOUND = {
    'coalesce': ('let eq = line.find("=") ?? return ""', 'line[eq + 1..]', 'eq + 1'),
    'or_throw': ('let eq = line.find("=") or_throw', 'line[eq + 1..]', 'eq + 1'),
    'two past': ('let eq = line.find("=>") ?? return ""', 'line[eq + 2..]', 'eq + 2'),
}


def program(bind, take, result=':>string | Missing'):
    return f'value_of = (line:string){result} => {{\n    {bind}\n    return {take}\n}}\nmain = () => printl(value_of("key=value") ?? "")\n'


def run(compiler, tmp_path, source, *arguments):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *arguments, path], capture_output=True, text=True, cwd=tmp_path)


@pytest.mark.parametrize('case', list(FOUND))
def test_a_slice_after_a_found_position_names_its_guard(compiler, tmp_path, case):
    bind, take, start = FOUND[case]
    result = run(compiler, tmp_path, program(bind, take), 'check')
    assert result.returncode != 0
    assert NOTE in result.stderr, result.stderr
    assert f'help: check the position first (`if {start} <=? line.length …`)' in result.stderr, result.stderr
    assert 'could be 1 while' not in result.stderr, result.stderr
    assert 'split_once' not in result.stderr, result.stderr


def test_the_named_guard_proves(compiler, tmp_path):
    source = '''value_of = (line:string):>string => {
    let eq = line.find("=") ?? return ""
    if eq + 1 <=? line.length {return line[eq + 1..]}
    ""
}
main = () => printl(value_of("key=value"))
'''
    listed = run(compiler, tmp_path, '$runtime_checks\n' + source, 'check', '--obligations')
    assert listed.returncode == 0 and listed.stdout == '', listed.stdout + listed.stderr
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'value\n'


@pytest.mark.parametrize('bind,take', [
    ('let eq = line.find("=") ?? return ""\n    let other = "abc"', 'other[eq + 1..]'),
    ('let eq = line.length - 3', 'line[eq + 1..]'),
])
def test_other_starts_keep_the_plain_help(compiler, tmp_path, bind, take):
    result = run(compiler, tmp_path, program(bind, take), 'check')
    assert result.returncode != 0
    assert 'cannot prove slice is in bounds' in result.stderr, result.stderr
    assert 'can give' not in result.stderr and 'check the position first' not in result.stderr, result.stderr
