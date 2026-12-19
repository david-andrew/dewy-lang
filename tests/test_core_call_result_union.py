"""A direct call's result declared as a literal union holds it; an extern's or another type's does not."""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps27/call_result_union.dewy').read_text()


@pytest.mark.parametrize('old,new,error', [
    # the callee's declared result is wider, or not refined
    ('pick = (n:int64):>Odd => {', 'Wide:type = 1 | 2 | 3\npick = (n:int64):>Wide => {', 'cannot prove refinement `pick(4) not=? 2`'),
    # an extern's result was never checked
    ('main = () => {', "$extern(name='abs')\nabs = (x:int32):>Odd\nmain = () => $unsafe {\n    let e:Odd = abs(2)", 'abs(2)'),
    # a call through a function parameter
    ('main = () => {', 'run = (g:(():>Odd)):>int64 => {\n    let r:Odd = g()\n    r\n}\nmain = () => {', 'cannot prove refinement `g() not=? 2`'),
])
def test_rejected(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)
