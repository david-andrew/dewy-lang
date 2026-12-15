"""A file's read_line reports a line that is not UTF-8 as InvalidUtf8, as read_text and standard
input do, and goes on with the next line (lib/std/task_input.jo __task_file_line,
lib/std/graphemes.jo __utf8_valid)."""
import subprocess

import pytest

from tests.support import compiler
from tests.waiting import patience

PROGRAM = r'''main = () => {
    let argv = args()
    if argv.length <? 2 exit(2)
    let opened = open_file(argv[1])
    if opened is? none exit(2)
    if opened is? Canceled exit(2)
    let f = opened
    loop true {
        let line = f.read_line()
        if line is? none break
        if line is? InvalidUtf8 { printl("<not UTF-8>") continue }
        if line is? (Canceled|FileError) exit(3)
        printl("{line.length} {line}")
    }
    f.close()
}
'''


@pytest.fixture(params=['default', 'release'])
def lines_program(compiler, tmp_path, request):
    source = tmp_path / 'lines.dewy'
    source.write_text(PROGRAM)
    binary = tmp_path / 'lines'
    flags = ['--release'] if request.param == 'release' else []
    built = subprocess.run([compiler, 'build', source, *flags, '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    return binary


@pytest.mark.parametrize('data, expected', [
    (b'ok\nb\xffd\ncaf\xc3\xa9\n', '2 ok\n<not UTF-8>\n4 café\n'),
    (b'\xed\xa0\x80\nlast', '<not UTF-8>\n4 last\n'),           # a surrogate's encoding
    (b'cut \xe2\x82\nend\r\n', '<not UTF-8>\n3 end\n'),         # a scalar cut short by the line break
    (b'\xc0\xaf\n\xf5\x80\x80\x80\n', '<not UTF-8>\n<not UTF-8>\n'),   # overlong; past U+10FFFF
    (b'x' * 70000 + b'\x80\n' + b'y' * 70000 + b'\nz', '<not UTF-8>\n70000 ' + 'y' * 70000 + '\n1 z\n'),
], ids=['middle', 'surrogate', 'cut', 'overlong', 'refill'])
def test_file_line_utf8(lines_program, tmp_path, data, expected):
    path = tmp_path / 'input.txt'
    path.write_bytes(data)
    ran = subprocess.run([lines_program, path], capture_output=True, timeout=patience(20))
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.decode() == expected
