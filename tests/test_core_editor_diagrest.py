"""Plain-language diagnostics for overflow, float conversions, call bindings and proof limits reach LSP."""
# Covers compiler/exact_fact_transfer.dewy, compiler/witness_nodes.dewy, compiler/float_ops.dewy,
# compiler/facts_ranges.dewy and compiler/witness_ops.dewy.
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
        "help: or keep it an `int`, or use `int64<overflow='wrap'>` or `int64<overflow='saturate'>` to wrap or saturate it",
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


