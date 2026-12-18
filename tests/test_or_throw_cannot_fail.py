"""`or_throw` on a value that cannot fail is an error (compiler/error_ops.dewy).

`a =? f(x) or_throw` is `(a =? f(x)) or_throw` (LANGUAGE.md's precedence table): it
compared `a` with `f(x)`'s failure and passed nothing on. The error names the grouping
that forwards the failure, which then compiles and runs.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

PRELUDE = 'E:type = type of error & [message:string]\nf = (x:int):>int | E => if x >? 0 {x} else {E["neg"]}\n'


def check(compiler, tmp_path, name, body, run=False):
    path = tmp_path / f'{name}.dewy'
    path.write_text(PRELUDE + f'main = () => {{\n    let a = 3\n{body}\n}}\n')
    return subprocess.run([compiler, 'run' if run else 'check', path], capture_output=True, text=True)


@pytest.mark.parametrize('op', ['=?', 'not=?'])
def test_comparing_a_failure_names_the_grouping(compiler, tmp_path, op):
    result = check(compiler, tmp_path, 'compared', f'    printl(a {op} f(3) or_throw)')
    assert result.returncode != 0
    assert "this compares with `f(3)`'s failure: `or_throw` here passes nothing on" in result.stderr, result.stderr
    assert 'write `(f(3) or_throw)` inside the comparison' in result.stderr, result.stderr
    fixed = check(compiler, tmp_path, 'grouped', f'    printl(a {op} (f(3) or_throw))\n    printl(a {op} (f(-1) or_throw))', run=True)
    assert fixed.stdout.splitlines()[:1] == ['true' if op == '=?' else 'false'], fixed.stdout + fixed.stderr
    assert 'neg' in fixed.stderr and fixed.returncode != 0, fixed.stderr


@pytest.mark.parametrize('body,shown', [
    ('    printl(5 or_throw)', '`5` cannot fail (it is int)'),
    ('    let b:int|E = f(2)\n    if b is? E return\n    printl(b or_throw)', '`b` cannot fail (it is int)'),
    ('    printl(a + 1 or_throw)', '`a + 1` cannot fail (it is int)'),
])
def test_value_that_cannot_fail(compiler, tmp_path, body, shown):
    result = check(compiler, tmp_path, 'plain', body)
    assert result.returncode != 0
    assert f'{shown}: `or_throw` here passes nothing on' in result.stderr, result.stderr
    assert 'help: remove `or_throw`, or put it on the operand that can fail' in result.stderr, result.stderr


@pytest.mark.parametrize('body', [
    '    printl(f(3) or_throw)',
    '    printl(4 or_throw<Canceled>)',
    # (checked constant arguments drop the failure from this call's type, not its callee's)
    '    printl(date("14/3/2027" "d/M/y") or_throw)',
])
def test_a_value_that_can_fail_is_accepted(compiler, tmp_path, body):
    path = tmp_path / 'fine.dewy'
    path.write_text(PRELUDE + f'main = ():>void | E | DateError => {{\n{body}\n}}\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert 'passes nothing on' not in result.stderr, result.stderr


def test_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = PRELUDE + 'main = () => {\n    let a = 3\n    printl(a =? f(3) or_throw)\n}\n'
        found = messages(client, tmp_path, source, name='eq.dewy')
        assert any('write `(f(3) or_throw)`' in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'eq.dewy').as_uri()},
            'position': position(source, 'a =? f(3)', 0),
        })
        assert res is not None and 'write `(f(3) or_throw)`' in res['contents']['value'], res
    finally:
        client.close()


def test_recursive_inferred_call_is_not_called_unfailing(compiler, tmp_path):
    # (while a recursive function's result is still inferred, its call is `never`: that is no
    # evidence the call cannot fail)
    path = tmp_path / 'rec.dewy'
    path.write_text('E:type = type of error & [message:string]\ndown = (n:int) => {\n    if n <? 0 {return E["neg"]}\n'
                    '    if n =? 0 {return 0}\n    down(n - 1) or_throw\n}\nmain = () => printl(down(3) ?? -1)\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert 'cannot fail' not in result.stderr, result.stderr
