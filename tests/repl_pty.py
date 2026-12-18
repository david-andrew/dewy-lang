"""Run the interactive prompt (plain `dewy` at a terminal) with scripted input.

The prompt starts only when standard input is a terminal, so the input goes through a
pseudo-terminal; standard output and error stay pipes. The prompt's line redrawing is
removed from the output, leaving the program's own output and the values shown.
"""
import os
import re
import signal
import subprocess
import threading

import pytest

from tests.waiting import patience

ANSI = re.compile(rb'\x1b\[[0-9;?]*[A-Za-z]')
REDRAW = re.compile(rb'(?:\r+(?:>>> |\.\.\. )[^\r\n]*)+(?:\r*\n)?')
BANNER = b'Dewy (:help for help; braces may span lines; ctrl-d quits)\n'


def start_drain(master):
    """Read and drop the terminal's echo of what is typed ahead, so it cannot fill its buffer."""
    def drain():
        try:
            while os.read(master, 4096):
                pass
        except OSError:
            pass

    thread = threading.Thread(target=drain, daemon=True)
    thread.start()
    return thread


def close_master(master, reader):
    """Close a pseudo-terminal's master once its reader thread has ended (every slave end closed).

    Closed while the reader may still read, the fd number goes to the next terminal opened and
    the old reader takes that terminal's output."""
    reader.join(timeout=patience(10))
    if not reader.is_alive():
        os.close(master)


def run_repl(compiler, text, cwd, env=None, timeout=20, args=()):
    """Feed text to the prompt; return a CompletedProcess whose stdout has no prompt drawing."""
    if os.name == 'nt':
        pytest.skip('the prompt is driven through a POSIX pseudo-terminal')
    import pty
    master, slave = pty.openpty()
    env = {**{k: v for k, v in os.environ.items() if k != 'NO_COLOR'}, **(env or {}), 'DEWY_REPL_HISTORY': str(cwd / 'repl-history')}
    process = subprocess.Popen([compiler, *args], cwd=cwd, env=env, stdin=slave,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True)
    os.close(slave)
    drain = start_drain(master)
    try:
        os.write(master, text.encode())
        out, err = process.communicate(timeout=patience(timeout))
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        out, err = process.communicate()
        raise
    finally:
        try:  # (the session program, its child, holds the terminal too)
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        close_master(master, drain)
    out = REDRAW.sub(b'', ANSI.sub(b'', out)).replace(BANNER, b'', 1).replace(b'\r', b'')
    return subprocess.CompletedProcess(process.args, process.returncode, out.decode(), err.decode())
