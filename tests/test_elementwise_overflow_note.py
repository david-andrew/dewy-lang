"""witness_ops wit_unsupported: an elementwise operation's overflow note names what the program
wrote, the elements of an array operand or a scalar operand, never the element local the
compiler made for it (`__b1e0`)."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('body, named', [
    ('a .+ b', 'the elements of `a`'),
    ('a .* b', 'the elements of `a`'),
    ('k .+ a', '`k`'),
])
def test_the_note_names_the_operand_as_written(compiler, tmp_path, body, named):  # noqa: F811
    program = tmp_path / 'note.dewy'
    program.write_text(f'f = (a:array<int64> b:array<int64> k:int64):>array<int64> => if a.length =? b.length {{ {body} }} else {{ [] }}\n'
                       'main = () => printl(f([1 2] [3 4] 5))\n')
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode != 0
    assert f'note: nothing bounds {named} here' in result.stderr, result.stderr
    assert '__b' not in result.stderr
