"""Native debugger value formatting through the editor and GDB."""

import shutil
import subprocess

from tests.test_debug_adapter import debug, line  # noqa: F401
from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def gdb_values(compiler, editor, at, expected):
    if not shutil.which('gdb'):
        return
    printer = compiler.parent.parent / 'lib/debug/dewy_gdb.py'
    ran = subprocess.run([
        'gdb', '--batch', '-nx', '-ex', f'source {printer}', '-ex', f'break {editor.source}:{at}',
        '-ex', 'run', '-ex', 'info args', '-ex', 'info locals', str(editor.source.with_name('program')),
    ], capture_output=True, text=True, timeout=patience(60), check=True)
    lines = ran.stdout.splitlines()
    for name, value in expected.items():
        assert f'{name} = {value}' in lines, ran.stdout + ran.stderr
    assert not any(line.startswith(('$', '__')) for line in lines), ran.stdout


def test_rational_spelling(debug, compiler):
    program = '''show = (fraction:rational whole:rational mixed:rational repeating:rational) => {
    printl"{fraction} {whole} {mixed} {repeating}"
}
main = () => show(1/3 rational(2) (19.99 * (8/100)) (0.1/3))
'''
    at = line('printl', program)
    editor = debug(program, [at])
    editor.stop()
    expected = {'fraction': '1/3', 'whole': '2', 'mixed': '1.5992', 'repeating': '0.0(3)'}
    assert editor.locals() == expected
    assert editor.evaluate('mixed') == '1.5992'
    gdb_values(compiler, editor, at, expected)


def test_byte_integers_show_numbers_including_record_fields(debug, compiler):
    program = '''Square:type = 0..63
Move:type = [src:Square dst:Square flags:uint8 delta:int8]
show = (src:Square byte:uint8 offset:int8 move:Move) => {
    printl"{src} {byte} {offset} {move}"
}
main = () => show(1 255 -127 Move[1 18 255 -127])
'''
    at = line('printl', program)
    editor = debug(program, [at])
    editor.stop()
    expected = {'src': '1', 'byte': '255', 'offset': '-127', 'move': '[src=1 dst=18 flags=255 delta=-127]'}
    assert editor.locals() == expected
    move = next(v for v in editor.list(editor.scopes()['Locals']) if v['name'] == 'move')
    assert {v['name']: v['value'] for v in editor.list(move['variablesReference'])} == {
        'src': '1', 'dst': '18', 'flags': '255', 'delta': '-127',
    }
    assert editor.evaluate('move.delta') == '-127'
    gdb_values(compiler, editor, at, expected)


def test_string_literal_union_members_are_quoted(debug, compiler):
    program = """Kind:type = ' ' | '-' | 'int' | '"' | '' | '<anonymous enumerator>'
Token:type = [kind:Kind]
show = (space:Kind dash:Kind word:Kind token:Token empty:Kind named:Kind) => {
    printl"{[space dash word token.kind empty named]}"
}
main = () => show(' ' '-' 'int' Token['"'] '' '<anonymous enumerator>')
"""
    at = line('printl', program)
    editor = debug(program, [at])
    editor.stop()
    expected = {
        'space': '" "', 'dash': '"-"', 'word': '"int"', 'token': r'[kind="\""]',
        'empty': '""', 'named': '"<anonymous enumerator>"',
    }
    assert editor.locals() == expected
    assert editor.evaluate('token.kind') == r'"\""'
    assert editor.evaluate("space =? ' '") == 'true'
    assert editor.evaluate("empty =? ''") == 'true'
    gdb_values(compiler, editor, at, expected)


def test_clamped_slice_and_zip_loop_show_only_source_locals(debug, compiler):
    program = '''show = (xs:array<int> start:int64) => {
    loop i in 0.. and x in xs[$clamp start..] {
        printl"{i} {x}"
    }
}
main = () => show([10 20 30] 1)
'''
    at = line('printl', program)
    editor = debug(program, [at])
    editor.stop()
    expected = {'xs': '[10 20 30]', 'start': '1', 'i': '0', 'x': '20'}
    assert editor.locals() == expected
    gdb_values(compiler, editor, at, expected)


def test_floats_match_printl_at_each_width(debug, compiler):
    program = '''show = (rounded:float64 whole:float64 fixed:float64 tiny:float32 huge:float64 zero:float32) => {
    printl"{rounded} {whole} {fixed} {tiny} {huge} {zero}"
}
main = () => show(0.07 1.0 0.00001 0.0000001 1e16 -0.0)
'''
    at = line('printl', program)
    editor = debug(program, [at])
    editor.stop()
    expected = {'rounded': '0.07', 'whole': '1.0', 'fixed': '0.00001', 'tiny': '1e-7', 'huge': '1e+16', 'zero': '-0.0'}
    assert editor.locals() == expected
    assert editor.evaluate('tiny') == expected['tiny']
    assert editor.evaluate('tiny + zero') == expected['tiny']
    gdb_values(compiler, editor, at, expected)
    editor.go()
    editor.dap.event('terminated')
    out = ''.join(e['body']['output'] for e in editor.dap.events if e['event'] == 'output' and e['body'].get('category') == 'stdout')
    assert out.strip() == ' '.join(expected.values())
