"""Verify net.tcp_send compiles with zero stdlib warnings."""
from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_net_tcp_send_emits_no_warnings(compiler, tmp_path):
    source = Path(__file__).parent / 'cases/netsweep_tcp_send_clean/echo_loopback.dewy'
    built = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'echo'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    assert 'warning:' not in built.stderr, built.stderr
