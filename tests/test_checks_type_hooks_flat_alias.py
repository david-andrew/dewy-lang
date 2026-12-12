"""The checks_type_hooks alias resolver preserves a flat array's length contract."""

import subprocess

from tests.support import ROOT, compiler  # noqa: F401


def test_flat_alias_shape_survives_resolution(compiler, tmp_path):
    source = ROOT / 'tests/cases/domainsweep2_flat_alias/fixed_length.dewy'
    binary = tmp_path / 'fixed_length'
    built = subprocess.run(
        [compiler, '--internal-proof-check', 'build', source, '-o', binary],
        capture_output=True, text=True,
    )
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout == source.with_suffix('.out').read_text()
