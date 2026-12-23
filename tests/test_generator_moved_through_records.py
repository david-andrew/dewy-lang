"""A record holding a generator, moved into another record and read under a second name. The
direct emitter (compiler/x64_baseline.dewy) asked for a copy helper before it gave the function
up, and the helper was refused at line 1 of a library file."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAM = '''A:type = [name:string g:generator<int64>]
B:type = [label:string a:A]
nums = (n:int64):>generator<int64> => lazy { loop i in [0..n) { i } }
main = () => {
    let a = A("x" g=nums(3))
    let b = B("y" a=a)
    let c = b
    REST
}
'''


@pytest.mark.parametrize('flags', [[], ['--debug'], ['--release']], ids=['default', 'debug', 'release'])
@pytest.mark.parametrize('rest, out', [('printl"{b.label} {c.label}"', 'y y\n'), ('c.label = "z"\n    printl"{c.label}"', 'z\n')],
                         ids=['read', 'moved'])
def test_it_is_not_copied(compiler, tmp_path, flags, rest, out):  # noqa: F811
    source, binary = tmp_path / 'main.dewy', tmp_path / 'main'
    source.write_text(PROGRAM.replace('REST', rest))
    built = subprocess.run([compiler, 'build', source, *flags, '-o', binary], capture_output=True, text=True, timeout=patience(20))
    assert built.returncode == 0, built.stderr
    assert subprocess.run([binary], capture_output=True, text=True, timeout=patience(10)).stdout == out
