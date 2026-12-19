"""refine_transfers: a direct call's result declared as a literal union holds it, an extern's too; another type's does not."""
from pathlib import Path

import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience


SOURCE = (Path(__file__).parent / 'cases/provergaps27/call_result_union.dewy').read_text()


@pytest.mark.parametrize('old,new,error', [
    # the callee's declared result is wider, or not refined
    ('pick = (n:int64):>Odd => {', 'Wide:type = 1 | 2 | 3\npick = (n:int64):>Wide => {', 'cannot prove refinement `pick(4) not=? 2`'),
    # a call through a function parameter
    ('main = () => {', 'run = (g:(():>Odd)):>int64 => {\n    let r:Odd = g()\n    r\n}\nmain = () => {', 'cannot prove refinement `g() not=? 2`'),
])
def test_rejected(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)


def test_extern_trusted(compiler, tmp_path):
    """An extern's refined result is trusted to satisfy its refinement (LANGUAGE.md, the C boundary)."""
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE.replace('main = () => {', "$extern(name='abs')\nabs = (x:int32):>Odd\nmain = () => {\n    let e:Odd = $unsafe abs(3)\n    printl(e)", 1))
    run = subprocess.run([compiler, path], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0 and run.stdout == '3\n3 133 1 30\n', run.stderr + run.stdout
