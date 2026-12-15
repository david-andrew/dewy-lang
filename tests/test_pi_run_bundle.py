"""Verify tools/pi_run.py bundles every module needed for remote execution."""
import os
import subprocess
import sys

from tools import cases, pi_run
from tests.waiting import patience


def test_pi_run_bundle_is_self_contained(tmp_path):
    failures = pi_run.prepare(tmp_path, cases.keyword_filter('cover11b_stack_3d/accepted'), repeat=1)
    assert failures == 0
    assert (tmp_path / 'tests' / 'waiting.py').is_file()
    for module in ('pi_run', 'cases', 'scratch', 'headless'):
        assert (tmp_path / 'tools' / f'{module}.py').is_file()
    # Import tools.pi_run from the bundle directory alone, matching remote execution.
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    proc = subprocess.run(
        [sys.executable, '-E', '-s', '-c', 'import tools.pi_run; print("ok")'],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=patience(30),
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == 'ok'
