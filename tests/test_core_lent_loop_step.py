"""facts_pushes: a counted loop's sum trusts a step declared in its body only while nothing lends it.

`let d = 1; set(@d); x = x + d` steps by whatever `set` stored, not by 1: the sum took d's
initializer, and an index or a narrow store of `x` was accepted on it.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

HEAD = '''set = (@v:int):>void => {{v = 5000000}}
f = (xs:array<int64 length=4>):>int64 => {{
    let x:int = {start}
    loop i in [0..2) {{
        let d:int = 1
        {change}
        {step}
    }}
    {use}
}}
printl(f([10 20 30 40]))
'''
STEPS = {'sum': 'x = x + d', 'plus': 'x += d', 'scaled': 'x = x * 2 + d', 'shifted': 'x = (x << 1) + d'}
USES = {'index': 'return xs[x]', 'narrow': 'let y:uint8 = x\n    return y'}


def source(change, step='sum', use='index', start=0):
    return HEAD.format(change=change, step=STEPS[step], use=USES[use], start=start)


@pytest.mark.parametrize('use', USES)
@pytest.mark.parametrize('step', STEPS)
@pytest.mark.parametrize('change', ['set(@d)', 'let p = @d; p = 5000000', 'd = 5000000'])
def test_rejects_a_step_changed_after_its_initializer(compiler, tmp_path, change, step, use):
    rejected(compiler, tmp_path, source(change, step, use), 'cannot prove')


@pytest.mark.parametrize('mode', [[], ['--release'], ['--internal-proof-check']])
@pytest.mark.parametrize('step,value', [('sum', 30), ('plus', 30), ('scaled', 40), ('shifted', 40)])
def test_keeps_an_unlent_step(compiler, tmp_path, step, value, mode):
    program = tmp_path / 'step.dewy'
    program.write_text(source('', step))
    front, back = (mode, []) if mode == ['--internal-proof-check'] else ([], mode)
    built = subprocess.run([compiler, *front, 'build', program, '-o', tmp_path / 'step', *back],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([tmp_path / 'step'], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout) == (0, f'{value}\n')
