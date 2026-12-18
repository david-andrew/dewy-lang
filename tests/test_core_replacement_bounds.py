"""facts_loops and facts_pushes check entry, all backedges and real exits."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


REPLACE = (Path(__file__).parent / 'cases/provergaps21/replacement.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_bad_replacement(compiler, tmp_path, write):
    src = '''show = (steps:array<int64>) => {
    let xs:array<int64> = [2 3]
    loop step in steps {
        if step =? 0 { xs = [9] }
        # write
    }
    printl(xs[0])
}
show([0 2])
'''
    rejected(compiler, tmp_path, mutation(src, 'xs', 'array<int64>', '[]', write), 'in bounds')


@pytest.mark.parametrize('loop', ['steps', '[0..steps.length)', '[0..2)'])
@pytest.mark.parametrize('write', [
    'xs = []', 'xs.clear()', 'xs.clear(); break', 'xs = []; continue',
    'xs.clear(); return', 'defer xs.clear()', 'if step =? 1 { xs.clear(); break }',
    'let other:array<int64> = []; [xs other] = [other xs]',
])
def test_lent_exit(compiler, tmp_path, loop, write):
    src = f'''reset = (@xs:array<int64 length >? 0> steps:array<int64>) => {{
    loop step in {loop} {{
        if step =? 0 {{ xs = [9] }}
        {write}
    }}
}}
let a:array<int64 length >? 0> = [1 2]
reset(@a [1 0])
printl(a[0])
'''
    rejected(compiler, tmp_path, src, 'refinement')


@pytest.mark.parametrize('old,new', [
    ('= [2 3]', '= []'),
    ('printl(xs[0])', 'printl(xs[1])'),
    ('xs = [9] }\n    }\n    printl(xs', 'xs = [9] }; xs.pop()\n    }\n    printl(xs'),
])
def test_lower_threshold(compiler, tmp_path, old, new):
    assert old in REPLACE
    rejected(compiler, tmp_path, REPLACE.replace(old, new), 'in bounds')


def test_replacement_invalidates_old_position(compiler, tmp_path):
    path = Path(__file__).parent / 'cases/loop_bounds/replaced_rejected.dewy'
    import subprocess
    result = subprocess.run([compiler, 'check', path], text=True, capture_output=True, timeout=30)
    assert result.returncode and 'xs[at]' in result.stderr
    assert result.stderr.count('error:') == 1, result.stderr
