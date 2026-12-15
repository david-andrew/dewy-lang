"""Exercise effect_scan, facts_loops and facts_slice_prep using checked builds."""

import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('name', ['calendar', 'optional_call', 'search_writes'])
def test_retained_position_with_proof_checks(compiler, tmp_path, name):
    case = ROOT / 'tests/cases/retained_position' / f'{name}.dewy'
    binary = tmp_path / name
    subprocess.run([compiler, '--internal-proof-check', 'build', case, '-o', binary],
                   check=True, capture_output=True, timeout=patience(60))
    run = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=patience(10))
    assert run.stdout == case.with_suffix('.out').read_text()
    assert run.stderr == ''
