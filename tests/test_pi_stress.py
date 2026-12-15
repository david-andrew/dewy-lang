"""Unit checks for the repeatable ARM64 concurrency stress runner (tools/pi_stress.py)."""
import os
import subprocess
import sys

from tools import cases, pi_stress
from tests.waiting import patience


def test_pi_stress_discovers_probes_and_concurrency_cases():
    all_items = list(pi_stress.discover_stress(cases.keyword_filter('')))
    names = {case.name for case, _ in all_items}
    assert 'arm64_stress/atomic_seqcst_cas' in names
    assert 'arm64_stress/cow_rc_stress' in names
    assert 'cover11b_cow_stress/uaf_and_leak' in names
    assert len(names) >= 100


def test_pi_stress_bundle_is_self_contained(tmp_path):
    failed, built = pi_stress.prepare(
        tmp_path,
        cases.keyword_filter('arm64_stress/parallel_worksteal'),
        repeat=2,
        max_secs=5.0,
        workers=1,
        probes_only=True,
    )
    assert failed == 0
    assert built == 2
    assert (tmp_path / 'tests' / 'waiting.py').is_file()
    for module in ('pi_stress', 'pi_run', 'cases', 'scratch', 'headless'):
        assert (tmp_path / 'tools' / f'{module}.py').is_file()
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    proc = subprocess.run(
        [sys.executable, '-E', '-s', '-c', 'import tools.pi_stress; print("ok")'],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=patience(30),
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == 'ok'


def test_pi_stress_skips_when_host_unreachable(capsys, monkeypatch):
    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 255, stdout='', stderr='ssh: connect failed')

    monkeypatch.setattr(subprocess, 'run', fake_run)
    rc = pi_stress.main(['--host', 'unreachable.invalid', '--probes-only'])
    assert rc == 0
    assert 'SKIP unreachable.invalid unavailable' in capsys.readouterr().out
