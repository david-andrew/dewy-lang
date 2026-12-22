"""facts_ranges, facts, witness_ops: an index error on an inclusive loop's variable says the range includes its end.

fact_range keeps the inclusive range loops being walked (fact_inclusive_loops), and an
upper-bound index failure on such a loop's variable adds a note at the range
(wit_inclusive_loop_note) pointing at the half-open form. A half-open loop, another index,
or a loop that has ended adds none.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

NOTE = 'which includes `xs.length`; `[0..xs.length)` stops before it'

CASES = {
    'inclusive': ('loop i in 0..xs.length {total += xs[i]}', True),
    'nested': ('loop j in [0..2) {loop i in 0..xs.length {total += xs[i] + j}}', True),
    'half_open': ('loop i in [0..xs.length) {total += xs[i + 1]}', False),
    'other_index': ('loop i in 0..xs.length {total += xs[k]}', False),
    'after_loop': ('loop i in 0..xs.length {total += i}\n    total += xs[k + 3]', False),
}


def source(body):
    return f'''f = (k:int):>int => {{
    let xs = [1 2 3]
    let total = 0
    if k <? 0 {{return 0}}
    {body}
    total
}}
main = () => printl(f(0))
'''


@pytest.mark.parametrize('case', sorted(CASES))
def test_inclusive_loop_note(compiler, tmp_path, case):
    body, noted = CASES[case]
    path = tmp_path / 'main.dewy'
    path.write_text(source(body))
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    text = run.stderr + run.stdout
    assert run.returncode != 0 and 'in bounds: `xs[' in text, text
    assert (NOTE in text) == noted, text
