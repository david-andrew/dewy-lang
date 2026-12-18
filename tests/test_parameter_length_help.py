"""An index a parameter's length leaves unproven names the declaration that states it
(compiler/witness_ops.dewy wit_length_parameter_help).

`values[0]` of a parameter `values:array<int64>` that no caller can be asked about (the
function escapes as a value) offered a guard or `.get` only; it now also offers
`values:array<int64 length >? 0>`, or `and length >? 0` when the parameter already has a
refinement. An `@` parameter, whose length the body may change, gets no such help.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_runs
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path

ESCAPED = 'first = (values:array<int64>):>int64 => values[0]\nmain = () => {\n    let f = @first\n    let xs:array<int64> = [4 5]\n    printl(f(xs))\n}\n'
REFINED = 'second = (xs:array<int64 xs.length <? 10>):>int64 => xs[1]\nmain = () => {\n    let xs:array<int64> = [1 2]\n    printl(second(xs))\n}\n'
STRING = 'third = (s:string) => s[2]\nmain = () => printl(third("abcd"))\n'


def test_parameter_length_named_at_its_declaration(compiler, tmp_path):
    assert_error(compiler, tmp_path, 'escaped.dewy', ESCAPED,
                 'help: or state it where the parameter is declared, `values:array<int64 length >? 0>`: each caller then proves it')
    assert_runs(compiler, tmp_path, 'escaped_fixed.dewy', ESCAPED.replace('values:array<int64>', 'values:array<int64 length >? 0>'), '4')
    assert_error(compiler, tmp_path, 'refined.dewy', REFINED,
                 'help: or add `and length >? 1` to the refinement on parameter `xs`')
    assert_runs(compiler, tmp_path, 'refined_fixed.dewy', REFINED.replace('xs.length <? 10>', 'xs.length <? 10 and length >? 1>'), '2')
    assert_error(compiler, tmp_path, 'string.dewy', STRING, '`s:string<length >? 2>`')
    assert_runs(compiler, tmp_path, 'string_fixed.dewy', STRING.replace('(s:string)', '(s:string<length >? 2>)'), 'c')


def test_resizable_parameter_gets_no_declaration_help(compiler, tmp_path):
    # (an `@` parameter can change length in the body: its declared length would not hold here)
    source = 'take = (@xs:array<int64>):>int64 => xs[0]\nmain = () => {\n    let f = @take\n    let xs:array<int64> = [7]\n    printl(f(@xs))\n}\n'
    stderr = assert_error(compiler, tmp_path, 'mutable.dewy', source, 'cannot prove index is in bounds')
    assert 'where the parameter is declared' not in stderr, stderr


def test_parameter_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = '\n'.join(messages(client, tmp_path, ESCAPED, later=True))
    finally:
        client.close()
    assert '`values:array<int64 length >? 0>`' in found, found
