"""A by-value argument is the value before the call, even when the same place is lent `@` in it.

compiler/x64_allocate.dewy allocate_release: a copy used once, `p = t` then `t = -p`, may share
`t`'s register only when nothing in between writes that register. A constant written to `t`
itself, `t = -2` between them, did: release builds printed 2 for 19 once `lend` was inlined
(nightly seed 83203871). Each place that can alias, a local, an expression of it, a field and an
element, in both argument orders, with and without another value kept alive across the call, in
default and release builds.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = '''$runtime_checks
Rec:type = [f:int64 g:int64]
lend = (@t:int64 p:int64):>void => {
    t = (-2)
    t = (-p)
}
lend_after = (p:int64 @t:int64):>void => {
    t = (-2)
    t = (-p)
}
'''

CASES = {
    'value': ('let x:int64 = (-19)', 'lend(@x x)', 'x'),
    'value_first': ('let x:int64 = (-19)', 'lend_after(x @x)', 'x'),
    'expression': ('let x:int64 = (-19)', 'lend(@x x + 0)', 'x'),
    'expression_first': ('let x:int64 = (-19)', 'lend_after(x + 0 @x)', 'x'),
    'field': ('let r = Rec[(-19) 5]', 'lend(@r.f r.f)', 'r.f'),
    'field_first': ('let r = Rec[(-19) 5]', 'lend_after(r.f @r.f)', 'r.f'),
    'element': ('let xs:array<int64> = [(-19) 7]', 'lend(@xs[0] xs[0])', 'xs[0]'),
    'element_first': ('let xs:array<int64> = [(-19) 7]', 'lend_after(xs[0] @xs[0])', 'xs[0]'),
}


def program(name, alive):
    init, call, shown = CASES[name]
    keep = '    let keep:array<float64> = [f]\n' if alive else ''
    return HEAD + f'''main = ():>void => {{
    let f:float64 = (-4.25)
    {init}
{keep}    {call}
    printl({shown})
}}
'''


@pytest.mark.parametrize('mode', ['default', 'release'])
@pytest.mark.parametrize('alive', [False, True], ids=['alone', 'alive'])
@pytest.mark.parametrize('name', sorted(CASES))
def test_value_argument_is_copied_before_the_call(compiler, tmp_path, name, alive, mode):  # noqa: F811
    path = tmp_path / 'main.dewy'
    path.write_text(program(name, alive))
    flags = ['--release'] if mode == 'release' else []
    run = subprocess.run([compiler, 'run', *flags, path], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0, run.stderr + run.stdout
    assert run.stdout.split() == ['19'], run.stdout
