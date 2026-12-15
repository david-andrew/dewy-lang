"""exact_fact_transfer exact_overflow_describe, witness_nodes wit_text and witness_ops
wit_element_of: an elementwise operation's overflow is reported as written (`a .+ b`), for each
of its elements, and its help names element types, never a check on `a + b` an array cannot
take."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('body, written', [
    ('a .+ b', 'a .+ b'), ('a .* b .+ c', 'a .* b .+ c'), ('(a .+ b) .* 2', '(a .+ b) .* 2'), ('k .* a', 'k .* a'),
])
def test_the_headline_writes_the_elementwise_form(compiler, tmp_path, body, written):  # noqa: F811
    program = tmp_path / 'each.dewy'
    program.write_text('f = (a:array<int64> b:array<int64> c:array<int64> k:int64):>array<int64> => '
                       f'if a.length =? b.length and b.length =? c.length {{ {body} }} else {{ [] }}\n'
                       'main = () => printl(f([1 2] [3 4] [5 6] 7))\n')
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode != 0
    assert f'cannot prove each element of `{written}` fits in int64' in result.stderr, result.stderr
    assert "or make the elements `int`, or" in result.stderr
    assert '$runtime_assert' not in result.stderr and 'int64.min <=?' not in result.stderr


def test_a_scalar_overflow_keeps_its_checks(compiler, tmp_path):  # noqa: F811
    program = tmp_path / 'scalar.dewy'
    program.write_text('f = (a:int64 b:int64):>int64 => a + b\nmain = () => printl(f(1 2))\n')
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))
    assert 'cannot prove `a + b` fits in int64' in result.stderr, result.stderr
    assert '$runtime_assert int64.min <=? (a + b)' in result.stderr
