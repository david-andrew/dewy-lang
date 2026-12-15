"""Arrays of differently typed integers compare element by element: compiler/binary_operator_checks.dewy
(br_mixed_array_eq) writes a call of the prelude's `__array_values_equal` (lib/prelude/arrays.dewy),
which compiler/checker_call_queries.dewy lets the checker's own call reach, while a program cannot
name it."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def run(compiler, tmp_path, source, verb='run'):
    (tmp_path / 'main.dewy').write_text(source)
    return subprocess.run([compiler, verb, 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_int64_and_int_arrays_compare(compiler, tmp_path):
    result = run(compiler, tmp_path, 'main = () => {\n    let xs:array<int64> = [0 1 2 3]\n'
                 '    let ys:array<int> = [0 1 2 3]\n    printl(xs =? ys)\n    printl(ys not=? xs)\n'
                 '    printl(xs =? [loop i in [0..3] i])\n}\n')
    assert result.returncode == 0 and result.stdout == 'true\nfalse\ntrue\n', result.stdout + result.stderr


def test_the_helper_stays_internal(compiler, tmp_path):
    result = run(compiler, tmp_path, 'main = () => printl(__array_values_equal([1] [1]))\n', 'check')
    assert result.returncode != 0
    assert '`__array_values_equal` is internal to the library' in result.stderr, result.stderr


def test_float_elements_still_rejected(compiler, tmp_path):
    result = run(compiler, tmp_path, 'main = () => {\n    let xs:array<int64> = [1]\n'
                 '    let fs:array<float64> = [1.0]\n    printl(xs =? fs)\n}\n', 'check')
    assert 'cannot compare array<int64> with array<float64>' in result.stderr, result.stderr
