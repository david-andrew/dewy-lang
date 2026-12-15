"""`$no_deadlocks` refuses polling (compiler/deadlock_polling.dewy), naming the wait and the form
that certifies; the certified form passes."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

MAIN = '''$no_deadlocks
let flag = atomic(0)
main = () => {{
    let c = channel<int64>(1)
    concurrent {{
        spawn {{
            c.send(1) or_throw
            c.close()
        }}
        {wait}
    }}
}}
'''


def check(compiler, tmp_path, wait):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(MAIN.format(wait=wait))
    return subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60), check=False)


@pytest.mark.parametrize('wait, texts', [
    ('loop c.try_receive is? Empty {}',
     ["this loop waits for an attempt on 'c' to succeed", 'wait with `receive` or `send`']),
    ('loop flag.load =? 0 {}',
     ["this loop waits for another task to set 'flag', by polling it", 'wait for a join instead']),
])
def test_polling_names_the_certified_form(compiler, tmp_path, wait, texts):  # noqa: F811
    checked = check(compiler, tmp_path, wait)
    assert checked.returncode != 0
    for text in texts:
        assert text in checked.stderr, checked.stderr


def test_certified_form_passes(compiler, tmp_path):  # noqa: F811
    checked = check(compiler, tmp_path, 'loop v in c or_throw { printl"{v}" }')
    assert checked.returncode == 0, checked.stderr
