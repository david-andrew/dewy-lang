"""A decimal literal combined with a float32 takes float32 in every arithmetic operator, including `/`
and `^` (compiler/arithmetic_calls.dewy, dewy_arithmetic_call: ac_decimal_literal), wherever the
expression is: a call's argument (asin, atan2: compiler/unit_ops.dewy), an operand, a result. A float64's
stays float64, and two literals stay exact."""
import os
import re
import subprocess

from tests.support import compiler  # noqa: F401
from tools.headless import headless
from tests.waiting import patience

FLOAT32 = ['x / 4.0', '4.0 / x', 'x ^ 2.0', '2.0 ^ x', 'x / -4.0', '-x / 4.0', '(x - 1.0) / 2.0', 'x / 4.0 - 0.1',
           'asin(x / 4.0)', 'asin(4.0 / x)', 'asin(x ^ 2.0)', 'asin((x - 1.0) / 2.0)', 'acos(x / 2.0)',
           'atan(1.0 / x)', 'atan2(x / 2.0 x)', 'atan2(x x / 2.0)', 'sin((x - 1.0) / 2.0 * rad)',
           'sin(x / 2.0 * rad)', 'hypot(x / 2.0 x)', 'exp(x ^ 0.5)', 'sqrt(1.0 / x)', 'take32(x / 3.0)']
FLOAT64 = ['y / 4.0', 'y ^ 2.0', 'asin(y / 4.0)', 'atan2(y / 2.0 y)', 'sin(y / 2.0 * rad)', 'x / y',
           'take64(x / 3.0) + y']


def _found(compiler, tmp_path, expr):
    src = tmp_path / 'width.dewy'
    src.write_text('from units import rad\ntake32 = (v:float32):>float32 => v\ntake64 = (v:float64):>float64 => v\n'
                   'main=()=>{\n    let x:float32 = 0.5\n    let y:float64 = 0.5\n'
                   f'    let r = {expr}\n    let s:string = r\n    printl(s)\n}}\n')
    env = {k: v for k, v in os.environ.items() if not k.startswith('DEWY_')}
    checked = subprocess.run([compiler, 'check', src], env=headless(env), capture_output=True, text=True,
                             timeout=patience(60))
    match = re.search(r'found (float32|float64|rational)', checked.stderr)
    assert match, f'{expr}\n{checked.stderr}'
    return match[1]


def test_literal_takes_float32_width(compiler, tmp_path):
    for expr in FLOAT32:
        assert _found(compiler, tmp_path, expr) == 'float32', expr
    for expr in FLOAT64:
        assert _found(compiler, tmp_path, expr) == 'float64', expr
    assert _found(compiler, tmp_path, '1.0 / 4.0') == 'rational'
