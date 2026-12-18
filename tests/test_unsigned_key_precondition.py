"""A uint64 key past int64.max is not lifted to callers as a wrong constant.

The checker holds `uint64.max` at the bound int64.max, so a lifted precondition
read `9223372036854775807 in? counts`. It now stays in the callee, with the
guard to write there (compiler/facts_preconds.dewy pc_extract_term).
"""
import subprocess

import pytest

from tests.support import compiler

CALLEE = 'largest = (counts:dict<{key} string>):>string => counts[{key}.max]\n'
CALLER = '''main = () => {{
    let counts:dict<{key} string> = []
    counts[{key}(args().length)] = "top"
{guard}    printl(largest(counts))
}}
'''


def check(compiler, tmp_path, name, key, guard=''):
    path = tmp_path / f'{name}.dewy'
    path.write_text(CALLEE.format(key=key) + CALLER.format(key=key, guard=guard))
    return subprocess.run([compiler, 'check', path], capture_output=True, text=True)


def test_unsigned_limit_key_stays_in_the_callee(compiler, tmp_path):
    result = check(compiler, tmp_path, 'unsigned', 'uint64')
    assert result.returncode != 0
    assert '9223372036854775807' not in result.stderr, result.stderr
    assert 'help: guard this operation with `if uint64.max in? counts`' in result.stderr, result.stderr


@pytest.mark.parametrize('guard', ['    let k:uint64 = 9223372036854775807\n    if k in? counts', '    if 9223372036854775807 in? counts'])
def test_a_guard_on_another_key_does_not_prove(compiler, tmp_path, guard):
    result = check(compiler, tmp_path, 'other', 'uint64', guard)
    assert result.returncode != 0, result.stderr


def test_signed_limit_key_still_lifts(compiler, tmp_path):
    result = check(compiler, tmp_path, 'signed', 'int64')
    assert 'cannot prove precondition `9223372036854775807 in? counts`' in result.stderr, result.stderr
    guarded = check(compiler, tmp_path, 'signed_guarded', 'int64', '    if int64.max in? counts')
    assert guarded.returncode == 0, guarded.stderr
