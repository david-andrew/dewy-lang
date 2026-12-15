"""The breakpoint probe in driver_commands does not block on a named pipe."""

import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='requires POSIX named pipes')
@pytest.mark.core_quick
def test_breakpoint_scan_does_not_open_path_literal(compiler, tmp_path):
    os.mkfifo(tmp_path / 'pipe')
    source = tmp_path / 'main.dewy'
    source.write_text('main = ():>void => printl(p"pipe".exists)\n')

    run = subprocess.run([compiler, 'run', source], capture_output=True, text=True, timeout=patience(10))
    assert run.returncode == 0, run.stderr
    assert run.stdout == 'true\n'
