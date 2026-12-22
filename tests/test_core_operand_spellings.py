"""Fit diagnostics name an expression holding a `??` or a float literal, not "this sum" or "the value".

compiler/witness_nodes.dewy: wit_text spells `a ?? b` in parentheses, `(o ?? 0) + t` and
`0 <=? (at.get("b") ?? -1)`, without them inside brackets, and a float literal as written; compiler/expr_source_hints.dewy: written_number reads
the literal at its position (`1024.0`, `1.5e3`). The obligation listing names the same expression.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ESCAPE = 'main = () => {let fs = [@f]}\n'

CASES = {
    'coalesce_left_operand': (
        'f = (o:int64|none t:int64):>int64 => (o ?? 0) + t\n' + ESCAPE,
        ['cannot prove `(o ?? 0) + t` fits in int64', '`let v = int((o ?? 0) + t)`']),
    'coalesce_right_operand': (
        'f = (o:int64|none t:int64):>int64 => t + (o ?? 0)\n' + ESCAPE,
        ['cannot prove `t + (o ?? 0)` fits in int64', '`let v = int(t + (o ?? 0))`']),
    'coalesce_index_comparison': (
        'f = (at:dict<string int64> names:array<string>):>string => names[at.get("b") ?? -1]\n' + ESCAPE,
        ['cannot prove index is in bounds: `names[at.get("b") ?? -1]` needs `0 <=? (at.get("b") ?? -1) <? names.length`']),
    'float_literal_conversion': (
        'f = (v:float64):>int64 => (v*1024.0) as int64\n' + ESCAPE,
        ['cannot prove `v*1024.0` fits in int64', 'v*1024.0 <? float64(int64.max)']),
    'float_exponent_conversion': (
        'f = (v:float64):>int64 => (v*1.5e3) as int64\n' + ESCAPE,
        ['cannot prove `v*1.5e3` fits in int64', 'v*1.5e3 <? float64(int64.max)']),
}


def check(compiler, path, *options):  # noqa: F811
    run = subprocess.run([compiler, 'check', *options, path], capture_output=True, text=True,
                         timeout=patience(30))
    return run, run.stderr + run.stdout


@pytest.mark.parametrize('name', sorted(CASES))
def test_error_names_the_expression(compiler, tmp_path, name):  # noqa: F811
    source, messages = CASES[name]
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    run, text = check(compiler, path)
    assert run.returncode != 0, text
    for message in messages:
        assert message in text, text
    assert 'this sum' not in text and 'the value fits' not in text and '(`let v = ...`)' not in text, text


@pytest.mark.parametrize('name', sorted(CASES))
def test_obligation_listing_names_the_expression(compiler, tmp_path, name):  # noqa: F811
    source, messages = CASES[name]
    path = tmp_path / 'main.dewy'
    path.write_text('$runtime_checks\n' + source)
    run, text = check(compiler, path, '--obligations')
    assert run.returncode == 0, text
    headline = messages[0].replace('cannot prove ', 'runtime check: ')
    assert headline in text, text
