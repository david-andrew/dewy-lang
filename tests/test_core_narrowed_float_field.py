"""float_ops: a guard on a narrowed name's float field holds for that name's later reads.

After `b is? Num and is_finite(b.v)`, `int(b.v)` is proven: the narrowed name's fields are
keyed on b itself. Every write that can reach b or its field forgets the guard, so a
conversion after one is still unproven.
"""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

import pytest

HEAD = '''Num:type = [v:float64]
Other:type = []
E:type = Num | Other
'''
UNPROVEN = 'it could be NaN or infinite'


def program(body, before='', setup=''):
    return f'''{HEAD}{before}
f = (x:float64):>int => {{
    let b:E = Num[1.0]
    {setup}
    if b is? Num and is_finite(b.v) {{
        {body}
    }}
    0
}}
main = () => printl(f(1.0 / 0.0))
'''


WRITES = {
    'reassign': dict(body='b = Num[x]\n        if b is? Num { return int(b.v) }'),
    'field': dict(body='b.v = x\n        return int(b.v)'),
    'unnarrow': dict(body='b = Other[]\n        b = Num[x]\n        if b is? Num { return int(b.v) }'),
    'lend': dict(before='spoil = (@e:Num x:float64):>void => { e.v = x }',
                 body='spoil(@b x)\n        return int(b.v)'),
    'shared_capture': dict(setup='let spoil = ($capture @b) => { b = Num[x] }',
                           body='spoil()\n        if b is? Num { return int(b.v) }'),
    'loop': dict(body='let t = 0\n        loop i in [0..3) {\n            t += int(b.v)\n            b.v = x\n        }\n        return t'),
    'other_name': dict(setup='let c:E = Num[x]', body='if c is? Num { return int(c.v) }'),
}


@pytest.mark.parametrize('name', sorted(WRITES))
def test_write_forgets_guard(compiler, tmp_path, name):
    rejected(compiler, tmp_path, program(**WRITES[name]), UNPROVEN)


def test_narrowed_copy_write_forgets(compiler, tmp_path):
    rejected(compiler, tmp_path, HEAD + '''Box:type = [e:E]
f = (x:float64):>int => {
    let bx:Box = [Num[1.0]]
    let b = bx.e
    if b is? Num and is_finite(b.v) {
        b.v = x
        return int(b.v)
    }
    0
}
main = () => printl(f(1.0 / 0.0))
''', UNPROVEN)


def test_guard_holds(compiler, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(program('return int(b.v)'))
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stderr + run.stdout
