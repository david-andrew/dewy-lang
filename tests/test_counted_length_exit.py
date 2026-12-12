"""Run the terminating-resize write cases against a counted range in facts_pushes."""
import re
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401


CASES = ROOT / 'tests/cases/loop_exit_resize'


@pytest.mark.parametrize('case', sorted(CASES.glob('prior_*.dewy')), ids=lambda p: p.stem)
def test_counted_range_rejects_stale_index(compiler, tmp_path, case):
    # Read through the counter, so both accesses depend on the current length.
    source, count = re.subn(
        r'loop i in 0\.\. and value in ([\w.]+) \{',
        r'loop i in [0..\1.length) {\n            let value = \1[i]',
        case.read_text(),
    )
    assert count == 1
    path = tmp_path / case.name
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode == 1
    assert case.with_suffix('.err').read_text().strip() in result.stderr
