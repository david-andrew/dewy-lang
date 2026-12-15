"""A bare name arm matches every value; any name but `_` warns, saying what it shadows, and one
hiding a value in scope is an error (it would read as comparing with it)."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

SOURCE = '''g = (n:int64|string):>string => match n {
    s:string => s
    int64 => "int"
}
h = (n:int64):>string => match n {
    other => "any {other}"
}
k = (n:int64):>string => match n {
    _ => "any"
}
printl(g(3) h(3) k(3))
'''


def test_bare_arm_warning(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(SOURCE)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True,
                             timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    warnings = [line for line in checked.stderr.splitlines() if 'bare name' in line]
    assert len(warnings) == 2, checked.stderr
    assert ':3:' in warnings[0] and "shadowing the type 'int64'" in warnings[0] and '`<int64>`' in warnings[0]
    assert ':6:' in warnings[1] and 'shadowing' not in warnings[1] and '`_` is the catch-all' in warnings[1]


def test_bare_arm_hiding_a_value_is_an_error(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text('''let limit = 5
f = (n:int64):>string => match n {
    limit => "limit {limit}"
}
printl(f(3))
''')
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True,
                             timeout=patience(30), check=False)
    assert checked.returncode != 0, checked.stdout + checked.stderr
    assert ":3:5: error: the bare name 'limit' hides the value 'limit'" in checked.stderr, checked.stderr
