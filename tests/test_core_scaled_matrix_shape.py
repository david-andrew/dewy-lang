"""nd_contract_query, nd_contract_ops: a float matrix scaled by a scalar keeps its shape.

`m * k`, `k * m` and `m / k` on an N-D float array give m's shape, axis by axis, so `Q = Q * 2.0`
keeps `length=[2 2]`. A differently shaped operand, or one a write changed before the scaling,
is still rejected against the declared shape.
"""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = {
    'other_shape': ('''main = () => {
    let Q:array<float64 length=[2 2]> = fill(0.5 2 2)
    let R:array<float64 length=[2 3]> = Q * 2.0
    printl(R[1 1])
}
''', 'cannot prove array shape/index contract'),
    'other_operand': ('''main = () => {
    let Q:array<float64 length=[2 2]> = fill(0.5 2 2)
    let P:array<float64 length=[2 3]> = fill(0.5 2 3)
    Q = P / 2.0
    printl(Q[1 1])
}
''', 'expected shape [2 2], found [2 3]'),
    'reassigned': ('''main = () => {
    let r = 2
    let P = zeros<float64>(r 2)
    r = 3
    P = zeros<float64>(r 2)
    let Q:array<float64 length=[2 2]> = 2.0 * P
    printl(Q[1 1])
}
''', 'cannot prove array shape/index contract'),
    'branch': ('''main = () => {
    let Q:array<float64 length=[2 2]> = fill(0.5 2 2)
    let n = 2
    if Q[0 0] >? 0.0 { n = 3 }
    let P = zeros<float64>(n 2)
    Q = P * 2.0
    printl(Q[1 1])
}
''', 'cannot prove refinement'),
    'lent': ('''regrow = (@m:array<float64 length=[_ _]>):>void => { m = zeros<float64>(3 2) }
main = () => {
    let P = zeros<float64>(2 2)
    regrow(@P)
    let Q:array<float64 length=[2 2]> = P * 2.0
    printl(Q[1 1])
}
''', 'cannot prove array shape/index contract'),
}


@pytest.mark.parametrize('name', sorted(CASES))
def test_scaled_shape_rejected(compiler, tmp_path, name):
    source, error = CASES[name]
    rejected(compiler, tmp_path, source, error)
