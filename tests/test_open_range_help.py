"""An open range that can run off its integer type names the end that stops it.

`loop i in [start..]` over an int8 steps past `int8.max` unless something ends
it first; the help says to end it there, `[start..int8.max]`, and the repaired
loop checks. A loop range spells its own start (compiler/facts_ranges.dewy); a
combined or stepped loop's hidden check knows only its cursor's type, which the
checker keeps (compiler/intrinsic_expressions.dewy), and names the end alone,
or both ends when the step's direction is unknown (compiler/facts_capture.dewy).
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_features import Client, compiler_path

HEADLINE = 'cannot prove the open range does not exhaust its integer type'

CASES = {
    # name: (program, help line, the range as written, the range repaired)
    'unit': (
        'main=():>void=>{let start:int8=126 let count:int64=0 loop i in [start..] {printl(i) count+=1 if count >? 3 {return}}}',
        'help: end it at `int8.max`, where it would run off the type: `[start..int8.max]`',
        '[start..]', '[start..int8.max]',
    ),
    'combined': (
        'main=():>void=>{let start:int64=9223372036854775806 let count:int64=0 loop i in [start..] and j in [0..4) {printl(i) count+=1 if count >? 3 {return}}}',
        'help: end it at `int64.max`, where it would run off the type: `..int64.max`',
        '[start..]', '[start..int64.max]',
    ),
    'combined_unsigned': (
        'main=()=>{let high:uint8=255 let last:int64=0\nloop x in [1] and i in high.. {last=i as int64}\nprintl(last)}',
        'help: end it at `uint8.max`, where it would run off the type: `..uint8.max`',
        'high..', '[high..uint8.max]',
    ),
    'stepped': (
        'main=():>void=>{let start:int64=9223372036854775806 let second:int64=9223372036854775807\nloop i in [start,second..] and x in [1 2 3] {printl(i)}}',
        "help: end it at the type's end it steps toward, where it would run off the type: `..int64.max` rising, `..int64.min` falling",
        '[start,second..]', '[start,second..int64.max]',
    ),
}


def check(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source + '\n')
    return subprocess.run([compiler, 'check', path], capture_output=True, text=True)


@pytest.mark.parametrize('name', CASES)
def test_open_range_names_the_end_that_stops_it(compiler, tmp_path, name):
    program, help_line, written, repaired = CASES[name]
    result = check(compiler, tmp_path, name, program)
    assert result.returncode != 0, result.stderr
    assert HEADLINE in result.stderr, result.stderr
    assert help_line in [line.strip() for line in result.stderr.splitlines()], result.stderr
    fixed = check(compiler, tmp_path, name + '_fixed', program.replace(written, repaired))
    assert fixed.returncode == 0, fixed.stderr


def test_open_range_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        text = CASES['unit'][0] + '\n'
        path = tmp_path / 'main.dewy'
        path.write_text(text)
        found = [d['message'] for d in client.set_text(path.as_uri(), text, 1)]
        while not any(HEADLINE in m for m in found):
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                found += [d['message'] for d in message['params']['diagnostics']]
        lines = [line for message in found for line in message.split('\n')]
        assert CASES['unit'][1] in lines, lines
    finally:
        client.close()


# A function reports its first unproven obligation only, since later ones may follow
# from it; an open range depends on its own start and step, so it is reported after
# another error too (compiler/witness_ops.dewy wit_fail `independent`).
EARLIER = {
    'dictionary': 'let d:dict<string int64>=[] printl(d["x"])',
    'index': 'let xs:array<int64>=[1 2] printl(xs[args().length])',
}


@pytest.mark.parametrize('earlier', EARLIER)
@pytest.mark.parametrize('name', ['unit', 'combined'])
def test_open_range_after_another_error_is_reported(compiler, tmp_path, earlier, name):
    program, help_line, _, _ = CASES[name]
    source = program.replace('{', '{' + EARLIER[earlier] + '\n', 1)
    result = check(compiler, tmp_path, f'{name}_{earlier}', source)
    assert result.returncode != 0, result.stderr
    assert result.stderr.count(': error: ') == 2, result.stderr
    assert HEADLINE in result.stderr, result.stderr
    assert help_line in [line.strip() for line in result.stderr.splitlines()], result.stderr


def test_error_after_an_open_range_is_still_held(compiler, tmp_path):
    # (the function's later obligations may follow from the open range's: still one error)
    program = CASES['combined'][0][:-1] + ' let d:dict<string int64>=[] printl(d["x"])}'
    result = check(compiler, tmp_path, 'held', program)
    assert result.stderr.count(': error: ') == 1 and HEADLINE in result.stderr, result.stderr
