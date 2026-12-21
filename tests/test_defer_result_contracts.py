"""A `defer` runs after a function's result is checked against its declared contract, so a
contract over a mutable parameter, `(@xs):>addr<(<? xs.length)>`, could be broken by the
cleanup the caller then trusts. Such a function rejects every `defer` in its body
(compiler/refine_rare.dewy ref_mutable_result), also when the result is a union arm,
`addr<(<? xs.length)> | error`, whose type its body context holds before the function's own.
A contract over parameters the cleanup cannot write still proves. The error names what the
contract reads and points at it; the editor shows the same text (refine_rare.dewy ref_defer_error,
reached through compiler/checks_thin.dewy statement_error).
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_features import Client, compiler_path

REJECTED = 'after the result is checked against its contract'
NOTE = 'note: a `defer` runs after each `return` has checked the result, so this function takes no `defer` at all'
HELP = 'help: do the cleanup before each `return` instead, or drop the contract from the result type'

FREE = '''f = (@xs:array<int>):>addr<(<? xs.length)> | error => {
BODY
}
wipe = (@n:array<int>):>void => {n.clear()}
main = () => {
    let ys:array<int> = [1 2 3]
    let i = f(@ys) or_throw
    printl(ys[i])
}
'''

GUARDED = '''    if xs.length =? 0 return error"empty"
    return 0'''

WRITES = {
    'clear': '    defer xs.clear()\n' + GUARDED,
    'pop': '    defer {let _ = xs.pop()}\n' + GUARDED,
    'reassignment': '    defer xs = []\n' + GUARDED,
    'mutating call': '    defer wipe(@xs)\n' + GUARDED,
    'nested block': '    if xs.length >? 5 {\n        defer xs.clear()\n    }\n' + GUARDED,
    'nested defer': '    defer {\n        defer xs.clear()\n    }\n' + GUARDED,
    'multiple': '    defer printl("done")\n    defer xs.clear()\n' + GUARDED,
    'return in a loop': '    defer xs.clear()\n    loop i in [0..xs.length) {\n        if xs[i] =? 2 return i\n    }\n    error"missing"',
    'defer in a loop': '    loop i in [0..xs.length) {\n        defer xs.clear()\n        if xs[i] =? 2 return i\n    }\n    error"missing"',
}

METHOD = '''Tree:type = [nodes:array<int>=[]]
Parser:type = [
    tree:Tree=Tree[]
    add = (n:int):>addr<(<? tree.nodes.length)> => {
        let id = tree.nodes.length
        tree.nodes.push(n)
        return id
    }
    parse = (n:int):>addr<(<? tree.nodes.length)> | error => {
        defer clear(@tree.nodes)
        if n <? 0 return error"negative"
        return add(n)
    }
    lookup = ():>int | error => {
        let id = parse(42) or_throw
        return tree.nodes[id]
    }
]
main = () => {
    let p = Parser[]
    printl(p.lookup() or_throw)
}
clear = (@n:array<int>):>void => {n.clear()}
'''

UNRELATED = '''f = (xs:array<int> @log:array<string>):>addr<(<? xs.length)> | error => {
    defer log.push("done")
    defer printl("leaving")
    if xs.length =? 0 return error"empty"
    return 0
}
main = () => {
    let xs:array<int> = [7 8 9]
    let log:array<string> = []
    let i = f(xs @log) or_throw
    printl("{xs[i]} {log.length}")
}
'''


def run(compiler, tmp_path, source, *arguments):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *arguments, path], capture_output=True, text=True, cwd=tmp_path)


@pytest.mark.parametrize('case', list(WRITES))
def test_a_defer_that_may_break_a_union_result_contract_is_rejected(compiler, tmp_path, case):
    result = run(compiler, tmp_path, FREE.replace('BODY', WRITES[case]), 'check')
    assert result.returncode != 0
    assert 'error: this `defer` could change `xs` ' + REJECTED in result.stderr, result.stderr
    assert "main.dewy:1:28: note: the result's contract, which reads `xs`, is declared here" in result.stderr, result.stderr
    assert NOTE in result.stderr and HELP in result.stderr, result.stderr


def test_a_method_defer_through_a_mutable_argument_is_rejected(compiler, tmp_path):
    result = run(compiler, tmp_path, METHOD, 'check')
    assert result.returncode != 0
    assert 'main.dewy:10:9: error: this `defer` could change `tree.nodes` ' + REJECTED in result.stderr, result.stderr


def test_a_plain_result_contract_still_rejects_a_defer(compiler, tmp_path):
    source = FREE.replace(' | error', '').replace('BODY', '    defer xs.clear()\n    return xs.length - 1').replace('f(@ys) or_throw', 'f(@ys)')
    result = run(compiler, tmp_path, source, 'check')
    assert result.returncode != 0
    assert REJECTED in result.stderr, result.stderr


def test_without_a_defer_the_union_result_contract_proves(compiler, tmp_path):
    source = FREE.replace('BODY', GUARDED)
    listed = run(compiler, tmp_path, '$runtime_checks\n' + source, 'check', '--obligations')
    assert listed.returncode == 0 and listed.stdout == '', listed.stdout + listed.stderr
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == '1\n'


def test_a_defer_writing_nothing_the_contract_reads_still_proves(compiler, tmp_path):
    listed = run(compiler, tmp_path, '$runtime_checks\n' + UNRELATED, 'check', '--obligations')
    assert listed.returncode == 0 and listed.stdout == '', listed.stdout + listed.stderr
    result = run(compiler, tmp_path, UNRELATED)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'leaving\n7 1\n'


def test_the_editor_shows_the_same_defer_error(tmp_path):
    source = FREE.replace('BODY', WRITES['clear'])
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = [d for d in client.set_text(path.as_uri(), source, 1) if d['severity'] == 1]
        assert len(diagnostics) == 1, diagnostics
        message = diagnostics[0]['message']
        assert 'this `defer` could change `xs` ' + REJECTED in message and NOTE in message and HELP in message, message
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': diagnostics[0]['range']['start'],
        })
        text = hover['contents']['value']
        assert REJECTED in text and HELP in text, text
    finally:
        client.close()
