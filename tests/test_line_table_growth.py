"""A file of many short lines: the table of line starts (`line_table.dewy`) grows past the room
it was first given, and must keep the starts already found. Those it lost were whatever the
memory held, so one padding proves little: several lengths of file, each with its error's line."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAM = '''scale = (x:int64):>int64 => x*2
main = () => {
    printl(flatten(cpu(scale.(gpu([1 2 3])))))
}
'''


@pytest.mark.parametrize('first', range(140, 200, 10))
def test_error_after_blank_lines(compiler, tmp_path, first):  # noqa: F811
    for blank in range(first, first + 10):
        source = tmp_path / f'blank{blank}.dewy'
        source.write_text('\n' * blank + PROGRAM)
        run = subprocess.run([compiler, 'check', str(source)], capture_output=True, text=True,
                             timeout=patience(20))
        assert run.returncode == 1, run.stdout + run.stderr
        assert f'{source.name}:{blank + 1}:29: error:' in run.stdout + run.stderr
