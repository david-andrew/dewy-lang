"""Unresolved non-waiting queue attempts taint only matching queue types."""
from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_cross_type_try_send_does_not_warn(compiler, tmp_path):
    source = Path(__file__).parent / 'cases/netsweep2_deadlock_types/cross_type_clean.dewy'
    built = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'cross'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    assert 'warning:' not in built.stderr, built.stderr


def test_same_type_and_spsc_pair_still_warn(compiler, tmp_path):
    source = Path(__file__).parent / 'cases/netsweep2_deadlock_types/same_type_warns.dewy'
    built = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'same'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    assert "queue wait on 'inbox' after non-waiting attempts" in built.stderr, built.stderr
    assert "queue wait on 'tx1/rx1' after non-waiting attempts" in built.stderr, built.stderr
