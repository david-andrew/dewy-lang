"""checker_call_resolve and rational_lookup: a negated division passed to an exact family's name,
`ceil(-b / a)`, in a module after another found the fraction, gives the fraction's int result, as
`ceil(q)` does; the division is checked before the members are chosen."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


FIRST = '''main = () => {
    let q = 7 / 3
    printl(round(q))
}
'''

SECOND = '''main = () => {
    let a = 3
    let b = -7
    printl(ceil(-b / a))
    printl(floor(-b / a) trunc(-b / a) abs(-b / a))
}
'''

ROOT = '''from p"first.dewy" import (main as first)
from p"second.dewy" import (main as second)
main = ():>void => {
    first()
    second()
}
'''


def test_negated_division_in_a_later_module(compiler, tmp_path):
    (tmp_path / 'first.dewy').write_text(FIRST)
    (tmp_path / 'second.dewy').write_text(SECOND)
    path = tmp_path / 'main.dewy'
    path.write_text(ROOT)
    run = subprocess.run([compiler, path], capture_output=True, text=True, timeout=patience(60), stdin=subprocess.DEVNULL)
    assert run.returncode == 0 and run.stdout == '2\n3\n2 2 7/3\n', run.stderr + run.stdout
