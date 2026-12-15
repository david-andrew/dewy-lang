"""proof_check re-checks a record's element-position invariant where it is relied on."""
from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

CASE = Path(__file__).resolve().parent / 'cases' / 'lent_records' / 'kept.dewy'


def test_record_elements_are_checked_positions(compiler, tmp_path, monkeypatch):  # noqa: F811
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    binary = tmp_path / 'kept'
    subprocess.run([compiler, '--internal-proof-check', 'build', CASE, '-o', binary], capture_output=True,
                   check=True, timeout=patience(90))
    assert b': record element positions' in binary.read_bytes()
    run = subprocess.run([binary], capture_output=True, check=True, timeout=patience(15))
    assert run.stdout == CASE.with_suffix('.out').read_bytes()
    kinds = {row.split('\t')[0] for row in report.read_text().splitlines()}
    assert {'record element positions', 'record length tie'} <= kinds
    plain = tmp_path / 'plain'
    subprocess.run([compiler, 'build', CASE, '-o', plain], capture_output=True, check=True, timeout=patience(90))
    assert b'record element positions' not in plain.read_bytes()
