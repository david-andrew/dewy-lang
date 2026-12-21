"""Standard output to a pipe is collected, and written out whenever someone may be waiting for it:
before a network wait (a server's readiness line), before reading standard input, before
waiting for a child, at a panic, and when Ctrl-C or SIGTERM ends the program (which still ends
by that signal). On a terminal every print shows at once, a prompt without a line break too.
(lib/core/rt.jo __out_signals, lib/net.dewy __wait, lib/std/process.jo __proc_wait)"""
import os
import pty
import select
import signal
import socket
import subprocess
import sys
import time

import pytest

from tests.child_signals import default_signals
from tests.support import compiler
from tests.waiting import patience

pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='POSIX pipes, signals and ptys')

SERVER = r'''import net
main = () => {
    let listener = net.tcp_listen(0) or_throw
    defer net.tcp_close(listener)
    printl("PORT {listener.port}")
    let peer = net.tcp_accept(listener) or_throw
    net.tcp_close(peer)
    printl("served")
}
'''

CHILD = r'''main = () => {
    let child = spawn("/bin/sh" ["-c" "read line; exit 3"]) or_throw
    printl("spawned")
    printl("status {child.wait ?? -1}")
}
'''

QUESTION = r'''main = () => {
    printl("first line")
    print("name? ")
    let name = readl or_throw
    printl("hello {name}")
}
'''

# (a busy loop: nothing in it writes output out. "busy" on standard error says it is about to
# print, which it does at once: printing to standard error would write out standard output.)
BUSY = r'''main = () => {
    printl("busy" file=stderr)
    printl("collected")
    print("partial")
    let i = 0
    loop true { i = i + 1 }
}
'''

PANIC = r'''$runtime_checks
main = () => {
    printl("before the panic")
    let xs = [1 2 3]
    printl(xs[int64(args().length) + 5])
}
'''

PROGRESS = r'''main = () => {
    print("step 1\r")
    let i = 0
    loop true { i = i + 1 }
}
'''


def build(compiler_bin, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    binary = tmp_path / name
    built = subprocess.run([compiler_bin, 'build', path, '-o', binary],
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    return binary


def read_line(stream, seconds=10.0):
    """One line from a pipe within seconds, or what came before the time ran out."""
    fd = stream.fileno()
    got = b''
    deadline = time.monotonic() + seconds
    while not got.endswith(b'\n') and time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], 0.05)
        if ready:
            chunk = os.read(fd, 1)
            if not chunk:
                break
            got += chunk
    return got


def read_pty(fd, want, seconds=10.0):
    got = b''
    deadline = time.monotonic() + seconds
    while want not in got and time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], 0.05)
        if ready:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            got += chunk
    return got


def test_output_flush_server_readiness(compiler, tmp_path):
    server = build(compiler, tmp_path, 'server', SERVER)
    proc = subprocess.Popen([server], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        line = read_line(proc.stdout)
        assert line.startswith(b'PORT ') and proc.poll() is None, (line, proc.poll())
        socket.create_connection(('127.0.0.1', int(line.split()[1])), timeout=patience(10)).close()
        out, err = proc.communicate(timeout=patience(10))
    finally:
        proc.kill()
    assert (proc.returncode, out) == (0, b'served\n'), err


def test_output_flush_before_child_wait_and_stdin(compiler, tmp_path):
    child = build(compiler, tmp_path, 'child', CHILD)
    proc = subprocess.Popen([child], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert read_line(proc.stdout) == b'spawned\n'
        proc.stdin.write(b'go\n')
        proc.stdin.close()
        assert proc.stdout.read() == b'status 3\n'
        assert proc.wait(timeout=patience(10)) == 0
    finally:
        proc.kill()
    question = build(compiler, tmp_path, 'question', QUESTION)
    proc = subprocess.Popen([question], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        assert read_line(proc.stdout) == b'first line\n'
        assert os.read(proc.stdout.fileno(), 64) == b'name? '
        proc.stdin.write(b'ada\n')
        proc.stdin.close()
        assert proc.stdout.read() == b'hello ada\n'
    finally:
        proc.kill()


@pytest.mark.parametrize('sig', [signal.SIGINT, signal.SIGTERM])
def test_output_flush_on_signal(compiler, tmp_path, sig):
    busy = build(compiler, tmp_path, 'busy', BUSY)
    proc = subprocess.Popen([busy], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            preexec_fn=default_signals)
    try:
        assert read_line(proc.stderr) == b'busy\n'
        time.sleep(0.3)
        proc.send_signal(sig)
        out, _ = proc.communicate(timeout=patience(10))
    finally:
        proc.kill()
    # (still ended by the signal, as a shell sees it, and nothing collected is lost)
    assert (proc.returncode, out) == (-sig, b'collected\npartial')


def test_output_flush_leaves_ignored_signal(compiler, tmp_path):
    busy = build(compiler, tmp_path, 'busy', BUSY)
    ignore = lambda: signal.signal(signal.SIGINT, signal.SIG_IGN)
    proc = subprocess.Popen([busy], stdout=subprocess.PIPE, stderr=subprocess.PIPE, preexec_fn=ignore)
    try:
        assert read_line(proc.stderr) == b'busy\n'
        time.sleep(0.3)
        proc.send_signal(signal.SIGINT)
        time.sleep(0.3)
        assert proc.poll() is None
        proc.terminate()
        out, _ = proc.communicate(timeout=patience(10))
    finally:
        proc.kill()
    assert (proc.returncode, out) == (-signal.SIGTERM, b'collected\npartial')


def test_output_flush_at_panic(compiler, tmp_path):
    panics = build(compiler, tmp_path, 'panics', PANIC)
    ran = subprocess.run([panics], capture_output=True, timeout=patience(10))
    assert (ran.returncode, ran.stdout) == (101, b'before the panic\n')


@pytest.mark.parametrize('name, source, shown', [
    ('progress', PROGRESS, b'step 1\r'),
    ('busy', BUSY, b'partial'),
    ('question', QUESTION, b'name? '),
])
def test_output_flush_terminal_shows_at_once(compiler, tmp_path, name, source, shown):
    binary = str(build(compiler, tmp_path, name, source))
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(binary, [binary])
    try:
        got = read_pty(fd, shown)
        assert shown in got, got
    finally:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        os.close(fd)
