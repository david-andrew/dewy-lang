"""A line starting with `.name` continues the expression before it: `fmt` indents it one level
past its statement, keeps it there on a second pass, and the program means what it does on one line."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

WRITTEN = '''main = () => {
    words = "b a c"
    .split' '
            .sorted
    total = [1 2]
        .length + 1
    printl"{words} {total}"
}
'''
LAID_OUT = '''main = () => {
    words = "b a c"
        .split' '
        .sorted
    total = [1 2]
        .length + 1
    printl"{words} {total}"
}
'''


def test_fmt_indents_member_lines(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'chain.dewy'
    source.write_text(WRITTEN)
    for _ in range(2):
        done = subprocess.run([compiler, 'fmt', source], capture_output=True, text=True, timeout=patience(60), check=False)
        assert done.returncode == 0, done.stdout + done.stderr
        assert source.read_text() == LAID_OUT
    run = subprocess.run([compiler, 'run', source], capture_output=True, text=True, timeout=patience(120), check=False)
    assert run.stdout == '["a" "b" "c"] 3\n', run.stdout + run.stderr
