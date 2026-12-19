"""Plain-language diagnostics for overflow, float conversions, call bindings and proof limits reach LSP."""
# Covers compiler/exact_fact_transfer.dewy, compiler/witness_nodes.dewy, compiler/float_ops.dewy,
# compiler/facts_ranges.dewy, compiler/witness_ops.dewy, compiler/facts_plans.dewy,
# compiler/proof_ops.dewy, compiler/exact_finalization.dewy and compiler/copy_ops.dewy.
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def lines_of(client, tmp_path, source):
    found = messages(client, tmp_path, source, later=True)
    return found, [line for message in found for line in message.split('\n')]


def test_integer_overflow_report_reaches_the_editor(client, tmp_path):
    source = 'inc = (a:int64):>int64 => a + 1\nmain = () => printl(inc(1))\n'
    found, lines = lines_of(client, tmp_path, source)
    text = '\n'.join(lines)
    assert 'cannot prove `a + 1` fits in int64: it overflows when `a` is `int64.max`' in text, found
    assert 'widen the destination' not in text, found
    assert 'a guard' not in text, found
    helps = [line for line in lines if line.startswith('help: ')]
    assert helps == [
        'help: check it first (`if a <? int64.max …`)',
        "help: or keep it an `int` (and the result of `inc` too), or convert with `int64<overflow='wrap'>(a + 1)` or `int64<overflow='saturate'>(a + 1)` to wrap or saturate it",
        'help: or stop the program when it fails: `$runtime_assert a <? int64.max`',
    ], helps


def test_float_to_int_report_reaches_the_editor(client, tmp_path):
    source = 'to_i64 = (x:float64):>int64 => int64(x)\nmain = () => printl(to_i64(2.5))\n'
    found, lines = lines_of(client, tmp_path, source)
    text = '\n'.join(lines)
    assert "cannot prove `x` fits in int64: it could be NaN, infinite, or outside int64's range" in text, found
    assert 'for the conversion to' not in text, found
    assert 'help: check it first (`if float64(int64.min) <=? x and x <? float64(int64.max) …`)' in lines, lines
    assert 'help: or stop the program when it fails: `$runtime_assert float64(int64.min) <=? x and x <? float64(int64.max)`' in lines, lines


def test_call_conversion_binds_before_checking_in_editor(client, tmp_path):
    source = 'run = ():>int => if args().length >? 0 {300} else {-5}\nmain = () => printl(uint8(run()))\n'
    found, lines = lines_of(client, tmp_path, source)
    text = '\n'.join(lines)
    assert "cannot prove `run()` fits in uint8: it could be outside uint8's range" in text, found
    assert 'help: bind it first (`let v = run()`), then check `if 0 <=? v and v <=? uint8.max …` and convert `v`' in lines, lines
    assert 'run() and run()' not in text, found


def test_erased_assertion_reaches_the_editor(client, tmp_path):
    erased = 'check_fn = (x:int64):>bool => x >? 0\nf = (x:int64) => { $assert check_fn(x) or true }\nmain = () => f(2)\n'
    found = messages(client, tmp_path, erased)
    text = '\n'.join(found)
    assert 'cannot prove assertion: `$assert` cannot evaluate `check_fn(x)` at compile time' in text, found
    assert 'help: bind the call\'s result to a variable first (`let v = ...`) and assert on `v`' in text, found


def test_unbounded_shift_no_panics_reaches_the_editor(client, tmp_path):
    shift = 'bit = (k:int64):>int64 & no panics => if k >=? 0 {1 << k} else {0}\nmain = () => printl(bit(2))\n'
    found, lines = lines_of(client, tmp_path, shift)
    text = '\n'.join(lines)
    assert "cannot prove `1 << k` fits in int64: it could be outside int64's range" in text, found
    assert 'help: bound the shift count first (`if 0 <=? k <? ...`)' in lines, lines
    assert 'runtime_assert' not in text and 'runtime_checks' not in text, found


def test_budget_assertion_reaches_the_editor(client, tmp_path):
    cond = ' and '.join(['x >? 0'] * 45)
    source = f'checked = (x:int64):>void & no panics => {{ $assert {cond} }}\nmain = () => checked(2)\n'
    found = messages(client, tmp_path, source)
    text = '\n'.join(found)
    assert 'cannot prove assertion: this condition is too large to check at compile time' in text, found
    assert 'help: split this condition into smaller `$assert` checks or helper functions' in text, found
    assert 'runtime_assert' not in text, found



