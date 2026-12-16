"""Check checker_generators, lower_group, lower_generators and effect_scan agree on folds."""
from pathlib import Path
import platform
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases' / 'generator_fold'


@pytest.mark.parametrize('source', sorted(CASES.glob('*.dewy')), ids=lambda src: src.stem)
@pytest.mark.parametrize('release', [False, True])
def test_generator_fold(compiler, tmp_path, source, release):
    binary = tmp_path / source.stem
    subprocess.run([compiler, 'build', source, '-o', binary, *(['--release'] if release else [])],
                   check=True, timeout=patience(30))
    output = subprocess.check_output([binary], text=True, timeout=patience(30))
    assert output == source.with_suffix('.out').read_text()
    if platform.system() == 'Linux' and shutil.which('nm'):
        symbols = subprocess.check_output(['nm', binary], text=True)
        assert ('__h_gen_step_' in symbols) == (source.stem in ('early', 'cleanup', 'twice'))


def test_generator_fold_preserves_producer_effects(compiler, tmp_path):
    source = tmp_path / 'check.dewy'
    source.write_text((CASES / 'effects.dewy').read_text().replace(
        'run = (xs:array<int64>):>int64 =>', 'run = (xs:array<int64>):>int64 & no allocates =>'))
    checked = subprocess.run([compiler, 'check', source], capture_output=True,
                             text=True, timeout=patience(30))
    assert checked.returncode != 0
    assert 'allocation exceeds the contract' in checked.stderr
    assert 'printl(x)' in checked.stderr
