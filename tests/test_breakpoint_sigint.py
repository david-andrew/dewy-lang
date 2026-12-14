"""ctrl-c (SIGINT) in a program with a `$breakpoint`: the compiler that hosts it
(compiler/repl_drive.dewy, `bp_main`) ignores it for its prompt, and gives the program what `dewy`
was started with. Started with ctrl-c ignored (a script's background job), the program runs on
through it, before the breakpoint and after; started with its default, it ends."""
import os
import platform
import signal
import subprocess
import time

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

pytestmark = pytest.mark.skipif(platform.system() != 'Linux', reason='the prompt hosts programs on Linux')

# (at each stop it says it is there, then waits to be let on: no signal can arrive elsewhere)
PROGRAM = '''main = () => {
    p"before.reached".write_text("") or_throw;
    loop not p"before.go".exists { sleep(5ms) or_throw }
    $breakpoint
    p"after.reached".write_text("") or_throw;
    loop not p"after.go".exists { sleep(5ms) or_throw }
    printl"done"
}
'''


@pytest.mark.parametrize('ignored', [True, False], ids=['started-ignoring', 'started-default'])
def test_the_program_has_the_ctrl_c_dewy_started_with(compiler, tmp_path, ignored):  # noqa: F811
    (tmp_path / 'program.dewy').write_text(PROGRAM)
    disposition = signal.SIG_IGN if ignored else signal.SIG_DFL
    ran = subprocess.Popen([compiler, 'program.dewy'], cwd=tmp_path, start_new_session=True,
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           env={**os.environ, 'TMPDIR': str(tmp_path), 'DEWY_REPL_HISTORY': ''},
                           preexec_fn=lambda: signal.signal(signal.SIGINT, disposition))

    def ctrl_c_at(stop):
        end = time.monotonic() + patience(120)
        while not (tmp_path / f'{stop}.reached').exists():
            assert ran.poll() is None and time.monotonic() < end, (stop, ran.poll())
            time.sleep(0.01)
        os.killpg(ran.pid, signal.SIGINT)  # (the compiler and the program, as a terminal does)

    try:
        ran.stdin.write(b'\\c\n')  # (the prompt's answer at the breakpoint)
        ran.stdin.flush()
        ctrl_c_at('before')
        if ignored:
            (tmp_path / 'before.go').write_text('')
            ctrl_c_at('after')
            (tmp_path / 'after.go').write_text('')
        out, err = ran.communicate(timeout=patience(120))
        if ignored:
            assert (ran.returncode, out) == (0, b'done\n'), (ran.returncode, out, err)
        else:
            assert ran.returncode == 128 + signal.SIGINT and out == b'', (ran.returncode, out, err)
    finally:
        try:
            os.killpg(ran.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        ran.wait()
