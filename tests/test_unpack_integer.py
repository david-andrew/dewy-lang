"""checks_assign_hooks.dewy gives a literal the element type of exact int targets."""
import subprocess

import pytest

from tests.support import compiler, patience  # noqa: F401


@pytest.mark.parametrize('targets, source, ok', [
    ('a b', 'id count', True),
    ('b a', 'id count + 1', True),
    ('a b', 'count id', True),
    ('a narrow', 'id count', False),
    ('narrow b', 'id count', False),
    ('a b', 'id "bad"', False),
])
def test_unpack_integer(compiler, tmp_path, targets, source, ok):
    path = tmp_path / 'assign.dewy'
    path.write_text(f'''put = (id:int64 count:int) => {{
    let a:int = 0
    let b:int = 0
    let narrow:int64 = 0
    [{targets}] = [{source}]
    printl(a b narrow)
}}
put(4 9223372036854775808)
''')
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    assert (run.returncode == 0) == ok, run.stderr
    if not ok:
        assert f'[{targets}] = [{source}]' in run.stderr and 'error:' in run.stderr, run.stderr
