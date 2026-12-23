"""Whether a record holds a generator is asked of the types it reaches
(compiler/checker_generators.dewy, gen_type_contains): a record on a cycle asked about while
another on it was being visited was taken to hold none, and its copy was reported in the library's text."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

A = 'A:type = [name:string b:(B | none)=none g:(generator<int64> | none)=none]\n'
B = 'B:type = [label:string a:(A | none)=none]\n'
MAIN = '''nums = (n:int64):>generator<int64> => lazy { loop i in [0..n) { i } }
main = () => {
    let a = A("x" g=nums(3))
    let b = B("y" a=a)
    let c = b
    c.label = "z"
    printl"LATER{c.label}"
}
'''


@pytest.mark.parametrize('types', [A + B, B + A], ids=['generator-first', 'generator-last'])
def test_a_copy_is_refused_where_it_is_written(compiler, tmp_path, types):  # noqa: F811
    source, out = tmp_path / 'main.dewy', tmp_path / 'main'
    source.write_text(types + MAIN.replace('LATER', '{b.label} '))
    refused = subprocess.run([compiler, 'build', source, '-o', out], capture_output=True, text=True, timeout=patience(20))
    assert refused.returncode != 0 and 'main.dewy:7:13: error: cannot copy a generator (B)' in refused.stderr, refused.stderr
    source.write_text(types + MAIN.replace('LATER', ''))
    subprocess.run([compiler, 'build', source, '-o', out], check=True, timeout=patience(20))
    assert subprocess.run([out], capture_output=True, text=True, timeout=patience(10)).stdout == 'z\n'
