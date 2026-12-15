"""A program's start may run the function values made by then that fit a call through one
(compiler/init_handles.dewy), and no others."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

EARLY = 'is used before it has its value'


def check(compiler, tmp_path, text):
    source = tmp_path / 'start.dewy'
    source.write_text(text)
    return subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60))


# (the handle's parameters and result, the call's handle, whether the one may be the other)
SHAPES = [
    ('():>int64 => late', '<():>int64>', '()', True),
    ('(x:int64):>int64 => x xor late', '<(x:int64):>int64>', '(3)', True),
    ('(x:int64 y:int64):>int64 => x xor y xor late', '<(x:int64):>int64>', '(3)', False),
    ('(x:string):>int64 => late xor x.length', '<(x:int64):>int64>', '(3)', False),
    ('(x:P):>int64 => late xor x.a', '<(x:Q):>int64>', '(Q[1])', False),
    ('(x:P):>int64 => late xor x.a', '<(x:P):>int64>', '(P[1])', True),
    ('(x:int64):>string => "{late xor x}"', '<(x:int64):>int64>', '(3)', False),
]


@pytest.mark.parametrize('body,held,args,runs', SHAPES)
def test_only_fitting_values_run(compiler, tmp_path, body, held, args, runs):
    other = {'()': '() => 1', '(3)': '(x:int64) => x', '(Q[1])': '(x:Q) => x.a', '(P[1])': '(x:P) => x.a'}[args]
    result = check(compiler, tmp_path, f'''P:type = [a:int64]
Q:type = [b:int64 a:int64=0]
f = {body}
let stored = [@f]
call = (g:{held}):>int64 => g{args}
h = {other}
let now = call(@h)
let late:int64 = 5
main = () => printl(now + stored.length)
''')
    assert (EARLY in result.stderr) == runs, result.stderr
    assert runs or result.returncode == 0, result.stderr
