"""An int64 store that may not fit names a repair that proves (compiler/exact_fact_transfer.dewy).

A result read through an index or a dictionary, which a guard cannot be written
on, is bound to a name first: the help spells the binding, the check and the
conversion, and the repaired program checks. An exact intermediate plus a
constant, `3*x + 1`, takes the guard on the whole value, which the facts follow
(tests/test_guard_repairs_compile.py); its headline names both ends unless the
facts rule one out.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_features import Client, compiler_path

BOTH = 'int64.min <=? v and v <=? int64.max'

CASES = {
    # name: (unproven function, headline tail, check in the help, repaired function)
    'dictionary_read': (
        'f=(x:int64):>int64=>{let d=[x->x] if x not in? d return 0\nd[x]+1}',
        '`d[x] + 1` fits in int64: it could be larger than `int64.max`',
        BOTH,
        f'f=(x:int64):>int64=>{{let d=[x->x] if x not in? d return 0\nlet v=int(d[x] + 1) if {BOTH} {{return int64(v)}} 0}}',
    ),
    'negated_read': (
        'f=(x:int64):>int64=>{let xs=[x] return -xs[0]}',
        '`-xs[0]` fits in int64: it overflows when its operand is `int64.min`',
        BOTH,
        f'f=(x:int64):>int64=>{{let xs=[x] let v=int(-xs[0]) if {BOTH} {{return int64(v)}} 0}}',
    ),
    'accumulated_read': (
        'f=(x:int64):>int64=>{let xs=[x x] let total:int64=0\nloop i in [0..xs.length) {total+=xs[i]*(i+1)}\ntotal}',
        '`total + xs[i]*(i + 1)` fits in int64',
        BOTH,
        f'f=(x:int64):>int64=>{{let xs=[x x] let total:int64=0\nloop i in [0..xs.length) {{let v=int(total + xs[i]*(i + 1)) if {BOTH} {{total=int64(v)}}}}\ntotal}}',
    ),
}


def check(compiler, tmp_path, body, name):
    source = tmp_path / f'{name}.dewy'
    source.write_text(f'{body}\nmain=()=>{{printl(f(args().length))}}\n')
    return subprocess.run([compiler, 'check', source], capture_output=True, text=True)


@pytest.mark.parametrize('name', CASES)
def test_unproven_store_names_a_binding_that_proves(compiler, tmp_path, name):
    body, headline, condition, repaired = CASES[name]
    result = check(compiler, tmp_path, body, name)
    assert result.returncode != 0, result.stderr
    assert headline in result.stderr, result.stderr
    help_lines = [line.strip() for line in result.stderr.splitlines() if 'help: bind its exact value first' in line]
    assert len(help_lines) == 1, result.stderr
    assert f'then check `if {condition} …` and convert `int64(v)`' in help_lines[0], help_lines
    assert 'check the operands before this operation' not in result.stderr, result.stderr
    # (a guard on the stored spelling would not be followed: none is offered)
    assert '$runtime_assert' not in result.stderr, result.stderr
    fixed = check(compiler, tmp_path, repaired, name + '_fixed')
    assert fixed.returncode == 0, fixed.stderr


def test_simple_operand_keeps_its_exact_guard(compiler, tmp_path):
    result = check(compiler, tmp_path, 'f=(x:int64):>int64=>x+3', 'simple')
    assert '`x + 3` fits in int64: it overflows when `x` exceeds `int64.max - 3`' in result.stderr, result.stderr
    assert 'help: check it first (`if x <=? int64.max - 3 …`)' in result.stderr, result.stderr
    assert 'bind its exact value' not in result.stderr, result.stderr


def test_compound_side_names_its_whole_guard(compiler, tmp_path):
    result = check(compiler, tmp_path, 'f=(x:int64):>int64=>if x >=? 0 3*x+1 else 0', 'compound')
    assert '`3*x + 1` fits in int64: it could be larger than `int64.max`' in result.stderr, result.stderr
    assert 'help: check it first (`if (3*x + 1) <=? int64.max …`)' in result.stderr, result.stderr
    assert 'bind its exact value' not in result.stderr, result.stderr


def test_binding_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        text = 'f=(x:int64):>int64=>{let xs=[x] return -xs[0]}\nprintl(f(args().length))\n'
        path = tmp_path / 'main.dewy'
        path.write_text(text)
        found = [d['message'] for d in client.set_text(path.as_uri(), text, 1)]
        while not any('-xs[0]' in m for m in found):
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                found += [d['message'] for d in message['params']['diagnostics']]
        lines = [line for message in found for line in message.split('\n')]
        assert f'help: bind its exact value first (`let v = int(-xs[0])`), then check `if {BOTH} …` and convert `int64(v)`' in lines, lines
    finally:
        client.close()
