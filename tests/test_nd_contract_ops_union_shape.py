"""Shaped result discovery through nested unions in nd_contract_ops and checks_type_hooks."""

import subprocess

from tests.support import ROOT, compiler  # noqa: F401


def test_nested_union_result_shape(compiler, tmp_path):
    source = ROOT / 'tests/cases/domainsweep2_union_shape/matching_result.dewy'
    binary = tmp_path / 'matching_result'
    built = subprocess.run(
        [compiler, '--internal-proof-check', 'build', source, '-o', binary],
        capture_output=True, text=True,
    )
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout == source.with_suffix('.out').read_text()
