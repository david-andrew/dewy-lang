"""Loop-carried record updates in compiler/opt_sra.dewy."""

import re
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_sra_update_reuses_record_lanes(compiler, tmp_path):
    source = Path(__file__).parent / 'cases' / 'sra_update' / 'transfer.dewy'
    exe = tmp_path / 'tally'
    built = subprocess.run([compiler, 'build', '--ir', source, '-o', exe],
                           capture_output=True, text=True, timeout=patience(30))
    assert built.returncode == 0, built.stdout + built.stderr
    assert subprocess.check_output([exe], text=True, timeout=patience(15)).strip() == '14 23'
    functions = re.split(r'^fn ', built.stdout, flags=re.MULTILINE)
    body = next(f for f in functions if f.startswith('f_totals_'))
    # The updated fields should stay in the same lanes from input to output.
    inputs = re.findall(r'v(\d+) = load a=1 ', body)
    outputs = re.findall(r'store a=0 b=(\d+) ', body)
    assert len(inputs) == 2 and inputs == outputs, body
    assert 'loop a=' in body, body
    assert not re.search(r'\b(?:mov|copy|call) a=', body), body
