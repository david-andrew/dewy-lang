"""An unpacking assignment that replaces an array inside a loop ends the loop's cached view of it.

Compiler leaves exercised here include facts_index_proofs (fact_storage_target), lower_group
(fp_begin) and proof_check.
"""

import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience

CASES = ROOT / 'tests/cases/unpack_storage'


@pytest.mark.parametrize('case', sorted(CASES.glob('*.out')), ids=lambda case: case.stem)
def test_unpack_storage_with_proof_checks(compiler, tmp_path, case):
    binary = tmp_path / case.stem
    subprocess.run([compiler, '--internal-proof-check', 'build', case.with_suffix('.dewy'), '-o', binary],
                   check=True, capture_output=True, timeout=patience(60))
    run = subprocess.run([binary], capture_output=True, text=True, timeout=patience(10))
    assert run.returncode == 0, run.stderr
    assert run.stdout == case.read_text()
