"""Build each caller in isolation so the golden batch cannot warm its module lookup."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('with_min', [False, True])
@pytest.mark.parametrize(('declarations', 'expression'), [
    ('expected = (mine:float64 theirs:float64):>float64 => '
     '1.0 / (1.0 + 10.0 ^ ((theirs - mine) / 400.0))', 'expected(200.0 200.0)'),
    ('pick = (x:float64):>float64 => x\npick = (_x:string):>float64 => -1.0', 'pick(1/2)'),
])
def test_numeric_overload_order(compiler, tmp_path, declarations, expression, with_min):
    (tmp_path / 'expr.dewy').write_text(f'{declarations}\nanswer = () => {expression}\n')
    (tmp_path / 'helper.dewy').write_text('unrelated = (x:rational):>rational => min(x 1)\n')
    imports = 'from p"expr.dewy" import answer\n'
    before = ''
    if with_min:
        imports += 'from p"helper.dewy" import unrelated\n'
        before = 'unrelated(0);\n'
    source = tmp_path / 'main.dewy'
    source.write_text(imports + 'main = () => {\n' + before + 'printl(answer())\n}\n')
    ran = subprocess.run([compiler, 'run', source], cwd=tmp_path, text=True,
                         capture_output=True, timeout=patience(60))
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.splitlines() == ['0.5']
