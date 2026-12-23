"""What a type holds is found by one search over the types it reaches
(compiler/ownership_types.dewy): records that all refer to one another once took time
exponential in their number, and an owner more than 16 records deep was refused."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

OWNER = '''$runtime_checks

let gone:int64 = 0
let made:int64 = 0
O:type = [
    id:int64
    $__drop__ = ():>void => { gone += 1 }
COPY]
'''
COPY = '    $__copy__ = ():>O => { made += 1; return O[id] }\n'


def run(compiler, tmp_path, program):  # noqa: F811
    source, out = tmp_path / 'main.dewy', tmp_path / 'main'
    source.write_text(program)
    built = subprocess.run([compiler, 'build', source, '-o', out], capture_output=True, text=True, timeout=patience(20))
    assert built.returncode == 0, built.stderr
    return subprocess.run([out], capture_output=True, text=True, timeout=patience(10)).stdout


def together(n, last=''):
    """n records, each with an optional field of every other one's type."""
    return '\n'.join(f'T{i}:type = [v:int64=0 ' + ' '.join(f'f{j}:(T{j} | none)=none' for j in range(n) if j != i)
                     + (last if i == n - 1 else '') + ']' for i in range(n)) + '\n'


def test_beside_an_owner(compiler, tmp_path):  # noqa: F811
    main = '''main = () => {
    let t = T0(v=3)
    let u = t
    u.v = 4
    let o = O(1)
    printl"{t.v} {u.v} {o.id}"
}
'''
    assert run(compiler, tmp_path, OWNER.replace('COPY', '') + together(20) + main) == '3 4 1\n'


@pytest.mark.parametrize('copies', [False, True])
def test_holding_an_owner(compiler, tmp_path, copies):  # noqa: F811
    main = '''main = () => {
    if true {
        let t = T0(v=3 f1=T1(v=5 f19=T19(o=O(7))))
        let u = tCOPY
        printl"{u.v}"
    }
    printl"{gone} {made}"
}
'''.replace('COPY', '.copy' if copies else '')
    owner = OWNER.replace('COPY', COPY if copies else '')
    assert run(compiler, tmp_path, owner + together(20, ' o:(O | none)=none') + main) == ('3\n2 1\n' if copies else '3\n1 0\n')


def test_an_owner_many_records_deep(compiler, tmp_path):  # noqa: F811
    types = 'T0:type = [v:int64=0 o:(O | none)=none]\n' + ''.join(
        f'T{i}:type = [v:int64=0 next:(T{i - 1} | none)=none]\n' for i in range(1, 40))
    value = 'T0(o=O(1))'
    for i in range(1, 40):
        value = f'T{i}(v={i} next={value})'
    main = 'main = () => {\n    if true {\n        let t = ' + value + '\n        printl"{t.v}"\n    }\n    printl"{gone}"\n}\n'
    assert run(compiler, tmp_path, OWNER.replace('COPY', '') + types + main) == '39\n1\n'
