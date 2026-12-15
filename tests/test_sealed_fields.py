"""sealed_fields: a program reads but cannot write the fields that hold a library type's
invariant (a rational in lowest terms, a UTC label's instant, a zoned time, a path) or a library
record's own `_` fields; every write form is an error that says to build a new value."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

WRITES = {
    'assignment': 'q.numerator = 2',
    'compound': 'q.denominator += 1',
    'lent': 'set(@q.numerator 3)',
    'closure': 'let f = ($capture @q):>void => { q.numerator = 4 }\n    f()',
    'defer': 'defer { q.numerator = 5 }',
}


@pytest.mark.parametrize('form', WRITES)
def test_rational_parts_are_read_only(compiler, tmp_path, form):  # noqa: F811
    program = tmp_path / 'w.dewy'
    program.write_text('set = (@n:int v:int):>void => { n = v }\n'
                       f'main = () => {{\n    let q = 1/2\n    {WRITES[form]}\n    printl(q)\n}}\n')
    built = subprocess.run([compiler, 'build', program, '-o', tmp_path / 'w'], capture_output=True, text=True,
                           timeout=patience(120))
    assert built.returncode != 0, built.stderr
    assert 'is read-only outside the library: a rational keeps its fraction in lowest terms' in built.stderr
    assert 'build a new value instead (`q = 2/2`)' in built.stderr


def test_reading_parts_and_rebuilding_is_fine(compiler, tmp_path):  # noqa: F811
    program = tmp_path / 'r.dewy'
    program.write_text('main = () => {\n    let q = 1/2\n    q = rational(q.numerator + 2 q.denominator)\n'
                       '    printl"{q} {q.numerator}"\n}\n')
    subprocess.run([compiler, 'build', program, '-o', tmp_path / 'r'], capture_output=True, check=True, timeout=patience(120))
    assert subprocess.run([tmp_path / 'r'], capture_output=True, timeout=patience(15)).stdout == b'3/2 3\n'
