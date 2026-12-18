"""A declared contract on a call's `@` argument, checked as the call returns, offers repairs that
work there (compiler/witness_ops.dewy, wit_recheck_help).

The help used to say "check it again after the call", but the check runs at the call, so a guard
or `$runtime_assert` written after it cannot satisfy it. The repairs: the callee's parameter keeps
the same contract; a named callee ends with a `$runtime_assert` of it; or the array is declared
without the contract and checked where it is read. A lambda's summary does not carry a
`$runtime_assert`, so that one is offered for named callees only.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_runs
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path

CLEAR = 'clear_all = (@xs:array<int64>):>void => {\n    loop xs.length >? 0 {xs.pop;}\n}\n'
NAMED = CLEAR + 'main = () => {\n    let xs:array<int64 length >? 0> = [1 2 3]\n    clear_all(@xs)\n    printl(xs[0])\n}\n'
LAMBDA = '''main = () => {
    let xs:array<int64 length >? 0> = [1 2 3]
    let f = (@ys:array<int64>):>void => {loop ys.length >? 0 {ys.pop;}}
    f(@xs)
    printl(xs[0])
}
'''
TOO_LATE = 'so a check after the call comes too late'


def test_named_call_recheck_offers_working_repairs(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'named.dewy', NAMED,
                          'the declared contract is checked as `clear_all(@xs)` returns, ' + TOO_LATE,
                          "give `clear_all`'s parameter the same contract, `array<int64 length >? 0>`",
                          'or end `clear_all` with a `$runtime_assert` of it on its parameter',
                          'or declare `xs` without the contract and check `if xs.length >? 0` where it is read')
    assert 'check it again after' not in stderr
    keep = 'keep = (@xs:array<int64 length >? 0>):>void => {\n    if xs.length >? 1 {xs.pop;}\n}\nmain = () => {\n    let xs:array<int64 length >? 0> = [1 2 3]\n    keep(@xs)\n    printl(xs[0])\n}\n'
    assert_runs(compiler, tmp_path, 'same_contract.dewy', keep, '1')
    asserted = 'clear_all = (@xs:array<int64>):>void => {\n    loop xs.length >? 1 {xs.pop;}\n    $runtime_assert xs.length >? 0\n}\nmain = () => {\n    let xs:array<int64 length >? 0> = [1 2 3]\n    clear_all(@xs)\n    printl(xs[0])\n}\n'
    assert_runs(compiler, tmp_path, 'callee_assert.dewy', asserted, '1')
    plain = CLEAR + 'main = () => {\n    let xs:array<int64> = [1 2 3]\n    clear_all(@xs)\n    if xs.length >? 0 {printl(xs[0])} else {printl("empty")}\n}\n'
    assert_runs(compiler, tmp_path, 'plain.dewy', plain, 'empty')


def test_lambda_call_recheck_offers_working_repairs(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'lambda.dewy', LAMBDA,
                          'the declared contract is checked as `f(@xs)` returns, ' + TOO_LATE,
                          "give `f`'s parameter the same contract, `array<int64 length >? 0>`",
                          'or declare `xs` without the contract')
    assert '$runtime_assert` of it on its parameter' not in stderr
    keep = LAMBDA.replace('(@ys:array<int64>):>void => {loop ys.length >? 0 {ys.pop;}}', '(@ys:array<int64 length >? 0>):>void => {if ys.length >? 1 {ys.pop;}}')
    assert_runs(compiler, tmp_path, 'lambda_same.dewy', keep, '1')


def test_use_after_call_still_rechecks_after(compiler, tmp_path):
    source = CLEAR + '''need = (xs:array<int64 length >? 0>):>int64 => xs[0]
main = () => {
    let xs:array<int64> = [1 2 3]
    if xs.length >? 0 {
        clear_all(@xs)
        printl(need(xs))
    }
}
'''
    stderr = assert_error(compiler, tmp_path, 'later.dewy', source, 're-check `if xs.length >? 0` after the call to clear_all')
    assert TOO_LATE not in stderr


def test_recheck_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = '\n'.join(messages(client, tmp_path, NAMED, later=True))
    finally:
        client.close()
    assert 'cannot prove refinement `xs.length >? 0`' in found, found
    assert 'help: the declared contract is checked as `clear_all(@xs)` returns, ' + TOO_LATE in found, found
