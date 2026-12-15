"""A single-filler send proven within queue capacity must not warn after timed/try ops."""
from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_send_within_cap_has_no_deadlock_warning(compiler, tmp_path):
    cases_dir = Path(__file__).parent / 'cases/docsweep_deadlock_send_cap'
    for name in ('ticker_send_before_timed_recv.dewy', 'try_send_within_cap_clean.dewy'):
        built = subprocess.run([compiler, 'build', cases_dir / name, '-o', tmp_path / name[:-5]],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stderr
        assert 'warning:' not in built.stderr, built.stderr
