"""Interactive PTY line editor, termios restoration, piped plain-read, and WASM stdin tests."""
import os
import pty
import select
import shutil
import subprocess
import termios
import time

import pytest

from tests.support import Scripts, compiler
from tests.waiting import patience

TTY_PROGRAM = r'''main = () => {
    loop true {
        let r = readl"> "
        match r {
            s:string => printl("LINE:{s}" file=stderr)
            e:EndOfInput => {
                printl("EOF" file=stderr)
                break
            }
            e:Canceled => {
                printl("CANCELED" file=stderr)
                break
            }
            e:FileError => {
                printl("ERR" file=stderr)
                break
            }
            e:InvalidUtf8 => {
                printl("NOT UTF-8" file=stderr)
                break
            }
        }
    }
}
'''

CTRL_C_RECOVER_PROGRAM = r'''main = () => {
    let first = readl"> "
    if first is? Canceled {
        printl("FIRST:CANCELED" file=stderr)
    } else {
        printl("FIRST:OTHER" file=stderr)
    }
    let second = readl"> " or_throw
    printl("SECOND:{second}" file=stderr)
}
'''

CTRL_C_THROW_PROGRAM = r'''main = () => {
    let s = readl"> " or_throw
    printl("GOT:{s}" file=stderr)
}
'''

CONSOLE_TTY_PROGRAM = r'''main = () => {
    let n = console.input_int("n? ") or_throw
    printl("INT:{n}" file=stderr)
    let line = console.input("p? ")
    if line is? EndOfInput {
        printl("IN:EOF" file=stderr)
    } else if line is? string {
        printl("IN:{line}" file=stderr)
    } else {
        printl("IN:OTHER" file=stderr)
    }
}
'''

WASM_PROGRAM = r'''main = () => {
    let input = 7
    let a = readl or_throw
    let b = readl"p: " or_throw
    let c = console.input("q: ") or_throw
    let n = console.input_int("n: ") or_throw
    let x = console.input_float("x: ") or_throw
    let l1 = console.read_line()
    let tail = console.read_stdin() or_throw
    let eof = readl
    printl("{input}|{a}|{b}|{c}|{n}|{x}|{l1 ?? ""}|{tail.trim}|{eof is? EndOfInput}")
}
'''


def _build(compiler_bin, tmp_path, name, source, release=False):
    src = tmp_path / f'{name}.dewy'
    src.write_text(source)
    binary = tmp_path / name
    flags = ['--release'] if release else []
    built = subprocess.run([compiler_bin, 'build', src, *flags, '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    return binary


def _drain(fd, duration=0.05):
    chunks = []
    deadline = time.monotonic() + duration
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        r, _, _ = select.select([fd], [], [], remaining)
        if not r:
            break
        try:
            data = os.read(fd, 4096)
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
    return b''.join(chunks)


def _wait_for_prompt(master_fd, buf, marker=b'\r> \x1b[K\r\x1b[2C', timeout=5.0):
    deadline = time.monotonic() + patience(timeout)
    while marker not in buf[0]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError(f'Timed out waiting for {marker!r}; got {buf[0]!r}')
        r, _, _ = select.select([master_fd], [], [], min(remaining, 0.1))
        if r:
            try:
                chunk = os.read(master_fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf[0] += chunk
    idx = buf[0].index(marker) + len(marker)
    consumed = buf[0][:idx]
    buf[0] = buf[0][idx:]
    return consumed


def _run_pty_session(binary, steps, prompt_marker=b'\r> \x1b[K\r\x1b[2C'):
    """Run binary attached to a real PTY, execute keystroke steps, and check termios restoration."""
    master_fd, slave_fd = pty.openpty()
    before_termios = termios.tcgetattr(slave_fd)
    pty_chunks = []
    try:
        proc = subprocess.Popen(
            [binary],
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=subprocess.PIPE,
            close_fds=True,
        )
        pending = [b'']
        for step in steps:
            if prompt_marker is not None:
                pty_chunks.append(_wait_for_prompt(master_fd, pending, marker=prompt_marker))
            if isinstance(step, bytes):
                os.write(master_fd, step)
            else:
                # Sequence of (bytes, marker): wait for the editor's redraw `marker` before the next
                # payload. A standalone ESC is told apart from a sequence by a short wait for more
                # bytes, so the next key must not be written until the editor has handled the ESC.
                for payload, marker in step:
                    os.write(master_fd, payload)
                    if marker is not None:
                        pty_chunks.append(_wait_for_prompt(master_fd, pending, marker=marker))
            pending[0] += _drain(master_fd, 0.02)
        rc = proc.wait(timeout=patience(10))
        pending[0] += _drain(master_fd, 0.05)
        pty_chunks.append(pending[0])
        stderr_text = proc.stderr.read().decode('utf-8', errors='replace')
        proc.stderr.close()
        after_termios = termios.tcgetattr(slave_fd)
        return rc, stderr_text, b''.join(pty_chunks), before_termios, after_termios
    finally:
        os.close(master_fd)
        os.close(slave_fd)


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_readl_tty_editing_and_termios_restore(compiler, tmp_path, release):
    binary = _build(compiler, tmp_path, f'tty_edit_{int(release)}', TTY_PROGRAM, release=release)

    steps = [
        # 1. Arrows Left/Right, Home/End, Backspace, Delete:
        # Type "helo!", Left x2 -> before "o", insert "l" -> "hello!", Home -> insert ">",
        # Delete '>' -> "hello!", End, Backspace -> "hello"
        b'helo!\x1b[D\x1b[Dl\x1b[H>\x1b[H\x1b[3~\x1b[F\x7f\r',

        # 2. Ctrl+A, Ctrl+E, Ctrl+B, Ctrl+F, Ctrl+D (delete char), Ctrl+K, Ctrl+U:
        # Type "xx_keep_drop", Ctrl+A, Ctrl+F x3 (at 'k'), Ctrl+U -> "keep_drop",
        # Ctrl+B x4 (at 'd'), Ctrl+K -> "keep_", Backspace -> "keep", Ctrl+E, type "Z", Ctrl+B, Ctrl+D -> "keep"
        b'xx_keep_drop\x01\x06\x06\x06\x15\x05\x02\x02\x02\x02\x0b\x7f\x05Z\x02\x04\r',

        # 3. Ctrl+W (delete word back) + word moves (Ctrl+Left, Alt+B, Ctrl+Right, Alt+F):
        # Type "one two three junk", Ctrl+W -> "one two three ",
        # Ctrl+Left (to 'three'), Alt+B (to 'two'), insert "X", Alt+F (past 'two'), Ctrl+Right (past 'three'),
        # insert "Y" -> "one Xtwo threeY "
        b'one two three junk\x17\x1b[1;5D\x1bbX\x1bf\x1b[1;5CY\r',

        # 4. History Up/Down preserving draft, then Up x2 to pick "keep" and edit:
        # Type "draft", Up (sees "one Xtwo threeY "), Down (restores "draft"),
        # Up, Up (sees "keep"), type "!" -> "keep!"
        b'draft\x1b[A\x1b[B\x1b[A\x1b[A!\r',

        # 5. Ctrl+R reverse incremental search:
        # First cancel search with Esc: type "tmp", Ctrl+R, type "keep", Esc (restores "tmp"), Ctrl+U (clears),
        # Then Ctrl+R, type "keep", Ctrl+R again (cycles from "keep!" to older "keep"), Enter -> "keep"
        [
            (b'tmp\x12keep', b"`keep': keep!\x1b[K"),  # the search shows the newest match
            (b'\x1b', b'\r> tmp\x1b[K\r\x1b[5C'),  # the search is canceled: the line is "tmp" again
            (b'\x15\x12keep\x12\r', None),
        ],

        # 6. UTF-8 combining cluster (e + U+0301), CJK wide chars, and ZWJ emoji cluster:
        # Type "caf" + "e\u0301" + "日本" + "👨‍👩‍👧‍👦" + "X"
        # Left x1 (before 'X'), Backspace (deletes ENTIRE ZWJ emoji in 1 press!),
        # Left x2 (past '本', '日'), insert "-", End, Left x1 (before 'X'), Left x2 (before '日'),
        # Left x1 (before '-'), Left x1 (before 'e\u0301'), Delete (deletes ENTIRE 'e\u0301' in 1 press!)
        # Wait: let's trace cleanly!
        # Start: "cafe\u0301日本👨‍👩‍👧‍👦X"
        # Left (before X), Backspace (deletes 👨‍👩‍👧‍👦) -> "cafe\u0301日本X" (cursor before X)
        # Left x2 (before 日) -> insert "!" -> "cafe\u0301!日本X" (cursor before 日)
        # Ctrl+A, Right x3 (before e\u0301), Delete (deletes e\u0301 as 1 cluster) -> "caf!日本X"
        ('cafe\u0301日本👨‍👩‍👧‍👦X'.encode('utf-8')
         + b'\x1b[D\x7f\x1b[D\x1b[D!\x01\x1b[C\x1b[C\x1b[C\x1b[3~\r'),

        # 7. Ctrl+D on empty line -> EndOfInput
        b'\x04',
    ]

    rc, stderr_text, pty_out, before, after = _run_pty_session(binary, steps)
    assert rc == 0, stderr_text
    assert after == before, 'termios mode was not restored after Ctrl+D / exit'
    lines = [line for line in stderr_text.splitlines() if line]
    assert lines == [
        'LINE:hello',
        'LINE:keep',
        'LINE:one Xtwo threeY ',
        'LINE:keep!',
        'LINE:keep',
        'LINE:caf!日本X',
        'EOF',
    ], lines
    # Verify wide-char cursor positioning (prompt "> " = 2 cols + "caf!" = 4 + "日本" = 4 -> col 10 -> \x1b[10C)
    assert b'\x1b[10C' in pty_out, f'expected wide-char cursor positioning in PTY output: {pty_out!r}'


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_readl_tty_ctrl_c_restores_termios(compiler, tmp_path, release):
    # Caught Canceled: recovers and reads a second line cleanly.
    bin_recover = _build(compiler, tmp_path, f'ctrlc_rec_{int(release)}', CTRL_C_RECOVER_PROGRAM, release=release)
    rc, stderr_text, _, before, after = _run_pty_session(bin_recover, [
        b'partial\x03',
        b'after\r',
    ])
    assert rc == 0, stderr_text
    assert after == before, 'termios mode was not restored after caught Ctrl+C'
    assert stderr_text.splitlines() == ['FIRST:CANCELED', 'SECOND:after']

    # Uncaught or_throw: propagates Canceled, exits non-zero, still restores termios.
    bin_throw = _build(compiler, tmp_path, f'ctrlc_throw_{int(release)}', CTRL_C_THROW_PROGRAM, release=release)
    rc, stderr_text, _, before, after = _run_pty_session(bin_throw, [b'abc\x03'])
    assert rc != 0, stderr_text
    assert 'Canceled' in stderr_text, stderr_text
    assert after == before, 'termios mode was not restored after uncaught Ctrl+C'


def test_readl_tty_console_input_int_and_read_line(compiler, tmp_path):
    binary = _build(compiler, tmp_path, 'console_tty', CONSOLE_TTY_PROGRAM)
    master_fd, slave_fd = pty.openpty()
    before = termios.tcgetattr(slave_fd)
    try:
        proc = subprocess.Popen([binary], stdin=slave_fd, stdout=slave_fd, stderr=subprocess.PIPE, close_fds=True)
        pending = [b'']
        _wait_for_prompt(master_fd, pending, marker=b'\rn? \x1b[K\r\x1b[3C')
        # Type invalid "4x", Enter -> retries -> Up arrow (gets "4x"), Backspace, "2", Enter -> 42
        os.write(master_fd, b'4x\r')
        _wait_for_prompt(master_fd, pending, marker=b'try again')
        _wait_for_prompt(master_fd, pending, marker=b'\rn? \x1b[K\r\x1b[3C')
        os.write(master_fd, b'\x1b[A\x7f2\r')
        # Next console.input("p? ") uses the line editor; send Ctrl+D -> EndOfInput
        _wait_for_prompt(master_fd, pending, marker=b'\rp? \x1b[K\r\x1b[3C')
        os.write(master_fd, b'\x04')
        rc = proc.wait(timeout=patience(10))
        _drain(master_fd, 0.05)
        stderr_text = proc.stderr.read().decode()
        proc.stderr.close()
        after = termios.tcgetattr(slave_fd)
    finally:
        os.close(master_fd)
        os.close(slave_fd)

    assert rc == 0, stderr_text
    assert after == before, 'termios mode was not restored after console.input_int / console.input'
    assert stderr_text.splitlines() == ['INT:42', 'IN:EOF']


def test_readl_piped_no_escape_codes(compiler, tmp_path):
    binary = _build(compiler, tmp_path, 'piped_plain', TTY_PROGRAM)
    ran = subprocess.run([binary], input=b'hello world\r\nsecond\n', capture_output=True, timeout=patience(10))
    assert ran.returncode == 0, ran.stderr
    assert b'\x1b' not in ran.stdout, f'unexpected escape codes in piped stdout: {ran.stdout!r}'
    assert ran.stdout == b'> > > '
    assert ran.stderr.decode().splitlines() == ['LINE:hello world', 'LINE:second', 'EOF']


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_readl_wasm_piped(compiler, tmp_path, release):
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node is needed to execute the generated web runner')
    src = tmp_path / f'wasm_readl_{int(release)}.dewy'
    src.write_text(WASM_PROGRAM)
    out = tmp_path / f'wasm_readl_{int(release)}'
    flags = ['--target', 'wasm32'] + (['--release'] if release else [])
    built = subprocess.run([compiler, 'build', src, *flags, '-o', out],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    scripts = Scripts()
    scripts.feed(out.with_suffix('.html').read_text())
    runner = tmp_path / f'wasm_readl_{int(release)}.cjs'
    runner.write_text('const dewyFs = require("fs");\n' + '\n'.join(scripts.parts))
    ran = subprocess.run(
        [node, runner],
        input=b'one\ntwo\nthree\n42\n3.5\nline4\nrest\n',
        capture_output=True,
        timeout=patience(20),
    )
    assert ran.returncode == 0, ran.stderr.decode()
    assert b'\x1b' not in ran.stdout, ran.stdout
    assert ran.stdout.decode() == 'p: q: n: x: 7|one|two|three|42|3.5|line4|rest|true\n'
