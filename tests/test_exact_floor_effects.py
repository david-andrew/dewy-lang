"""effect_classifiers.dewy preserves caller facts only across the floor helpers."""
import subprocess

import pytest

from tests.support import compiler, patience  # noqa: F401
from tests.test_prover_snapshot_writes import COMMON, WRITES


@pytest.mark.parametrize('change', ['unchanged', 'operand', *WRITES])
def test_exact_floor_writes(compiler, tmp_path, change):
    source = tmp_path / 'floor.dewy'
    operand = 'read_score()' if change == 'operand' else 'now'
    source.write_text(COMMON + '''
visit = (now:int) => {
    xs = [1]
    if true {
        ''' + WRITES.get(change, '') + '''
    }
    printl(''' + operand + '''%16 + now//3)
    $assert xs.length =? 1
}
visit(16)
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if change == 'unchanged':
        assert run.returncode == 0, run.stderr
    else:
        assert run.returncode != 0, source.read_text()
        assert 'error:' in run.stderr and '$assert xs.length' in run.stderr, run.stderr


@pytest.mark.parametrize('items', ['[]', '[1 2]'])
def test_exact_floor_endpoint(compiler, tmp_path, items):
    source = tmp_path / 'endpoint.dewy'
    source.write_text('''
visit = (@xs:array<int> now:int) => {
    loop i in [0..xs.length] {
        printl(now%16)
        printl(xs[i])
    }
}
let items:array<int> = ''' + items + '''
visit(@items 16)
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode != 0 and 'printl(xs[i])' in run.stderr, run.stderr
