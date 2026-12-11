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
