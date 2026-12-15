"""Deadlock precision part 2: peer drain/close decides waits despite non-waiting attempts."""
from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_peer_drain_and_close_is_clean(compiler, tmp_path):
    source = Path(__file__).parent / 'cases/netsweep3_deadlock_peer/peer_drain_close_clean.dewy'
    built = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'clean'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    assert 'warning:' not in built.stderr, built.stderr


def test_branched_close_and_nonloop_drain_still_warn(compiler, tmp_path):
    branched = Path(__file__).parent / 'cases/netsweep3_deadlock_peer/branched_close_warns.dewy'
    b1 = subprocess.run([compiler, 'build', branched, '-o', tmp_path / 'branched'],
                        capture_output=True, text=True, timeout=patience(60))
    assert b1.returncode == 0, b1.stderr
    assert "queue wait on 'inbox' after non-waiting attempts" in b1.stderr, b1.stderr

    nonloop = Path(__file__).parent / 'cases/netsweep3_deadlock_peer/nonloop_drain_warns.dewy'
    b2 = subprocess.run([compiler, 'build', nonloop, '-o', tmp_path / 'nonloop'],
                        capture_output=True, text=True, timeout=patience(60))
    assert b2.returncode == 0, b2.stderr
    assert "queue wait on 'c' after non-waiting attempts" in b2.stderr, b2.stderr
