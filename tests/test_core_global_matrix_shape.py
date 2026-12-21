"""checker_global_initialization: a module binding's written N-D shape is part of its type.

`P:array<float64 length=[2 2]>` at module level keeps its rank and extents as a local binding's
do (nd_binding_shape), so functions index it by them; every write that could give it another
shape is checked against the declaration.
"""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


HEAD = '''P:array<float64 length=[2 2]> = fill(0.5 2 2)
f = ():>float64 => P[1 1]
'''
REFUTED = 'expected shape [2 2], found [3 3]'


@pytest.mark.parametrize('write', [
    # a whole write, at the top level, in a function, deferred, or in a closure
    'P = fill(1.0 3 3)',
    'g = ():>void => { P = fill(1.0 3 3) }\ng()',
    'g = ():>void => { defer P = fill(1.0 3 3) }\ng()',
    'main = () => {\n    let h = () => { P = fill(1.0 3 3) }\n    h()\n}',
    # through a reference, or a copy written back
    'main = () => {\n    let r = @P\n    r = fill(1.0 3 3)\n}',
    'let c = P\nc = fill(1.0 3 3)\nP = c',
])
def test_reshaping_write_refuted(compiler, tmp_path, write):
    rejected(compiler, tmp_path, HEAD + write + '\nprintl(f())\n', REFUTED)


@pytest.mark.parametrize('write,error', [
    # a lend to a parameter that may reshape it
    ('g = (@m:array<float64 length=[_ _]>):>void => { m = fill(1.0 3 3) }\ng(@P)', "keeps `P`'s declared shape"),
    ('g = (@m:array<float64>):>void => { m = fill(1.0 3 3) }\ng(@P)', '`@` parameters need an exact match'),
    # a swap with an unshaped matrix
    ('let Q:array<float64> = fill(float64(1) 3 3)\n[P Q] = [Q P]', 'cannot assign array<float64>'),
    # the first value, as a const too
    ('', 'matches its declared extent'),
])
def test_reshaping_lend_rejected(compiler, tmp_path, write, error):
    head = HEAD if write else HEAD.replace('fill(0.5 2 2)', 'fill(0.5 3 2)')
    rejected(compiler, tmp_path, head + write + '\nprintl(f())\n', error)
    if not write:
        rejected(compiler, tmp_path, 'const ' + head + '\nprintl(f())\n', error)
