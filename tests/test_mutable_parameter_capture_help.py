"""A closure changing an enclosing `@` array parameter is told a form that compiles
(compiler/expr_error_context.dewy; the rejections in compiler/partition_ops.dewy and
compiler/lower_group.dewy).

`$capture @output` of an `@` parameter is rejected outside a proven `parallel_range`
fork, so the help for an implicit capture offers the closure's own `@` parameter
instead, and the rejection names that repair; a fork's rejection names its slices.
"""
import subprocess

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''encode = (data:array<uint8> @output:array<uint8>):>void => {{
    write = ({head}b:uint8):>void => {{
        output.push(b)
    }}
    loop c in data {{write({arg}c)}}
}}
main = () => {{
    let out:array<uint8> = []
    encode([1 2 3] @out)
    printl(out)
}}
'''
HELP = 'take \'output\' as the closure\'s own `@` parameter, `(@output:array<uint8> ...) => ...`, and pass `@output` at each call'


def run(compiler, tmp_path, head, arg=''):
    path = tmp_path / 'enc.dewy'
    path.write_text(SOURCE.format(head=head, arg=arg))
    return subprocess.run([compiler, 'run', path], capture_output=True, text=True)


def test_implicit_capture_help_offers_a_parameter(compiler, tmp_path):
    result = run(compiler, tmp_path, '')
    assert "this closure changes 'output', which it captures implicitly" in result.stderr, result.stderr
    assert HELP in result.stderr, result.stderr
    assert '$capture @output' not in result.stderr, result.stderr
    repaired = run(compiler, tmp_path, '@output:array<uint8> ', '@output ')
    assert repaired.returncode == 0 and repaired.stdout == '[1 2 3]\n', repaired.stdout + repaired.stderr


def test_explicit_capture_rejection_names_the_repair(compiler, tmp_path):
    result = run(compiler, tmp_path, '$capture @output ')
    assert result.returncode != 0
    assert ("a closure cannot capture the `@` parameter 'output' to change it: take it as the closure's own "
            "`@` parameter, `(@output:array<uint8> ...) => ...`, and pass `@output` at each call") in result.stderr, result.stderr


def test_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = SOURCE.format(head='', arg='')
        found = messages(client, tmp_path, source, name='enc.dewy')
        assert any(HELP in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'enc.dewy').as_uri()},
            'position': position(source, 'output.push', 0),
        })
        assert res is not None and HELP in res['contents']['value'], res
    finally:
        client.close()
