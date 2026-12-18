"""A precondition lifted to a call names what the caller checks, in the caller's own terms
(compiler/facts_preconds.dewy pc_call_atom_text).

The help said "establish `0 <? values.length` before calling `first`", in the callee's
parameter names; it now says to check `xs.length >? 0`, the argument written at the call, and
falls back to the callee's text when an argument is a call or has no plain spelling.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_runs
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path

LIFTED = '''first = (values:array<int>):>int => values[0]
main = () => {
    let xs:array<int> = []
    loop line in ["1" "2" "x"] {if int(line) is? int xs.push(int(line) ?? 0)}
    printl(first(xs))
}
'''
INDEX = '''get = (values:array<int> at:int):>int => values[at]
main = () => {
    let xs:array<int> = [3 4]
    let i = xs.length - 3
    printl(get(xs i))
}
'''


def test_lifted_precondition_names_the_argument(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'lifted.dewy', LIFTED,
                          'help: check `xs.length >? 0` before calling `first` (`if xs.length >? 0 …`)')
    assert 'establish `0 <? values.length`' not in stderr
    guarded = LIFTED.replace('printl(first(xs))', 'if xs.length >? 0 {printl(first(xs))}')
    assert_runs(compiler, tmp_path, 'lifted_fixed.dewy', guarded, '1')
    assert_error(compiler, tmp_path, 'index.dewy', INDEX, 'help: check `i >=? 0` before calling `get`')
    # (an argument that is a call cannot be repeated in a guard: the callee's text stays)
    called = 'mk = ():>array<int> => [loop x in [1 2 3] if x >? 1 x]\n' + INDEX.replace('let i = xs.length - 3', 'let i = 1').replace('get(xs i)', 'get(mk() i)')
    assert_error(compiler, tmp_path, 'called.dewy', called, 'help: establish `at <? values.length` before calling `get`')


def test_caller_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        lifted = '\n'.join(messages(client, tmp_path, LIFTED, later=True))
    finally:
        client.close()
    assert 'check `xs.length >? 0` before calling `first`' in lifted, lifted
