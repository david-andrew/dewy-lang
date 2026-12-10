"""What ends a narrowing (compiler/narrowing_lifetimes.dewy): each way its variable may change is refused."""
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler, patience  # noqa: F401

CASES = Path(__file__).resolve().parent / 'cases/narrowing_lifetime'


@pytest.mark.parametrize('case', sorted(CASES.glob('*.err')), ids=lambda case: case.stem)
def test_narrowing_ends(compiler, case):  # noqa: F811
    checked = subprocess.run([compiler, 'check', case.with_suffix('.dewy')],
                             capture_output=True, text=True, timeout=patience(60))
    assert checked.returncode and case.read_text().strip() in checked.stderr, checked.stderr


def test_narrowing_names_what_ended_it(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'ended.dewy'
    source.write_text('let seen:int64? = 4\nforget = ():>void => { seen = none }\nmain = () => {\n'
                      '    if seen isnt? none {\n        forget()\n        printl(seen // 2)\n    }\n}\n')
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60))
    assert 'it was tested, but line 5 may have changed it since' in checked.stderr, checked.stderr
