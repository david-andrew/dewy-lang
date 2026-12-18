"""`%` and `//` of floats name what to write instead (compiler/arithmetic_calls.dewy):
`mod(x y)`, floored as `%` is, and `(x / y).floor`; each repair compiles and runs."""
import subprocess

import pytest

from tests.support import compiler


@pytest.mark.parametrize('expr, shown, repair, out', [
    ('x % y', '`mod(x y)` gives a float\'s remainder, floored as `%` is', 'mod(x y)', '0.5'),
    ('x // y', '`(x / y).floor` rounds a float quotient down', '(x / y).floor', '-3.0'),
])
def test_float_remainder_names_the_repair(compiler, tmp_path, expr, shown, repair, out):
    path = tmp_path / 'f.dewy'
    source = 'f = (x:float64 y:float64):>float64 => {}\nmain = () => printl(f(-5.5 2.0))\n'
    path.write_text(source.format(expr))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode != 0 and shown in result.stderr, result.stderr
    path.write_text(source.format(repair))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == out + '\n' and 'warning' not in ran.stderr, ran.stdout + ran.stderr
