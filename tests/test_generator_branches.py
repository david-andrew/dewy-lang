"""Exercise branch-only consumers on the lower_generators fused path."""

from pathlib import Path
import platform
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases' / 'generator_branches'


@pytest.mark.parametrize('source', sorted(CASES.glob('*.dewy')), ids=lambda src: src.stem)
@pytest.mark.parametrize('release', [False, True])
def test_generator_branches_stay_fused(compiler, tmp_path, source, release):
    if platform.system() != 'Linux' or not shutil.which('nm'):
        pytest.skip('Linux symbol check needs nm')
    binary = tmp_path / source.stem
    flags = ['--release'] if release else []
    subprocess.run([compiler, 'build', source, *flags, '-o', binary],
                   check=True, timeout=patience(30))
    symbols = subprocess.check_output(['nm', binary], text=True)
    assert ' main' in symbols
    assert '__h_gen_step_' not in symbols
