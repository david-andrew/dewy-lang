"""Shared checker_generators, effect_scan and lower_generators zip decisions."""

from pathlib import Path
import platform
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases' / 'generator_zip'


@pytest.mark.parametrize('name', ['filter', 'no_alloc', 'counter', 'order', 'managed', 'snapshot'])
@pytest.mark.parametrize('release', [False, True])
def test_generator_zip_has_no_step_helpers(compiler, tmp_path, name, release):
    if platform.system() != 'Linux' or not shutil.which('nm'):
        pytest.skip('Linux symbol check needs nm')
    binary = tmp_path / name
    flags = ['--release'] if release else []
    subprocess.run([compiler, 'build', CASES / f'{name}.dewy', *flags, '-o', binary],
                   check=True, timeout=patience(30))
    symbols = subprocess.check_output(['nm', binary], text=True)
    assert ' main' in symbols
    assert '__h_gen_step_' not in symbols


def test_generator_zip_checks_right_effects(compiler, tmp_path):
    source = tmp_path / 'partner.dewy'
    source.write_text((CASES / 'no_alloc.dewy').read_text().replace(
        'let z:int64 = y + 1', 'printl("right {y}"); let z:int64 = y + 1'))
    checked = subprocess.run([compiler, 'check', source], capture_output=True,
                             text=True, timeout=patience(30))
    assert checked.returncode != 0
    assert 'allocation exceeds the contract' in checked.stderr
