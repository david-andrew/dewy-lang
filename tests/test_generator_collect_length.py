"""Fresh generator spreads use checker_generators, facts_capture and facts_pushes.
The count belongs to the collected array value and cannot survive a change of length.
"""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401
from tests.test_allocation_count_late_guard import WRITES as COUNT_WRITES
from tests.test_prover_snapshot_writes import COMMON, WRITES


@pytest.mark.parametrize('path', ['unchanged', *WRITES])
def test_collected_length_after_write(compiler, tmp_path, path):
    source = tmp_path / 'change.dewy'
    source.write_text(COMMON + '''
main = () => {
    let g = lazy loop i in [0..1) { i }
    xs = [g...]
    $assert xs.length =? 1
    if true {
        ''' + WRITES.get(path, '') + '''
    }
    $assert xs.length =? 1
}
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert run.returncode == 0, run.stderr
    else:
        assert run.returncode != 0, source.read_text()
        assert '$assert xs.length' in run.stderr and 'error:' in run.stderr, run.stderr
        last = source.read_text().rstrip().count('\n')
        assert f':{last}:' in run.stderr, run.stderr


@pytest.mark.parametrize('end,index', [('0)', '0'), ('2]', '3'), ('2)', '2')])
def test_collected_endpoint(compiler, tmp_path, end, index):
    path = tmp_path / 'endpoint.dewy'
    path.write_text(f'''main = () => {{
    let g = lazy loop i in [0..{end} {{ i }}
    let xs = [g...]
    printl(xs[{index}])
}}
''')
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode != 0 and 'error: index is not in bounds' in run.stderr, run.stderr


# The generator took a snapshot when count was zero. A later guard on the
# changed local cannot tell us anything about the number of remaining yields.
CHANGES = {
    **COUNT_WRITES,
    'later_argument': ('set_two = (_n:int @v:int):>void => { v = 2 }', 'set_two(count @count)'),
    'copy_between_writes': ('', 'count = 1\nlet previous = count\ncount = previous + 1'),
    'self_extend': ('', 'let a = [1]\na.extend(a)\ncount = a.length'),
    'place_loop': ('', 'let a = [2]\nloop @item in a { count = item }'),
    'global_call': ('let count:int = 0\nquiet = ():>int => { count = 2; 0 }', 'let ignored = quiet()'),
}


@pytest.mark.parametrize('name', CHANGES)
def test_guard_after_count_write(compiler, tmp_path, name):
    preamble, change = CHANGES[name]
    initial = '' if name == 'global_call' else 'let count = width'
    path = tmp_path / 'snapshot.dewy'
    path.write_text(f'''{preamble}
read = (width:int):>int => {{
    {initial}
    let g = lazy loop i in [0..count) {{ i }}
{indent(change, '    ')}
    let row = [g...]
    if count <=? 1 return 0
    return row[1]
}}
main = () => printl(read(0))
''')
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode != 0, path.read_text()
    assert 'index is in bounds' in run.stderr and 'return row[1]' in run.stderr, run.stderr
