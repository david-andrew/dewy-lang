"""Native debugger value formatting through the editor and GDB."""

import shutil
import subprocess

from tests.test_debug_adapter import debug, line  # noqa: F401
from tests.support import compiler  # noqa: F401


def gdb_values(compiler, editor, at, expected):
    if not shutil.which('gdb'):
        return
    printer = compiler.parent.parent / 'lib/debug/dewy_gdb.py'
    ran = subprocess.run([
        'gdb', '--batch', '-nx', '-ex', f'source {printer}', '-ex', f'break {editor.source}:{at}',
        '-ex', 'run', '-ex', 'info args', '-ex', 'info locals', str(editor.source.with_name('program')),
    ], capture_output=True, text=True, timeout=60, check=True)
    lines = ran.stdout.splitlines()
    for name, value in expected.items():
        assert f'{name} = {value}' in lines, ran.stdout + ran.stderr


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
