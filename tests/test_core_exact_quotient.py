"""effect_scan and effect_control must retain and explain real allocation costs."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('change', [
    'derivative = large',
    'replace(@derivative large)',
    'let f = @replace; f(@derivative large)',
    'let f = ($capture @derivative large:int) => { derivative = large }; f(large)',
    'let other:int = 0; [derivative other] = [large 1]',
    '{ defer replace(@derivative large) }',
    'let old = derivative; derivative = large; if old =? 0 return 0',
    'later(large @derivative)',
])
def test_unbounded_dividend(compiler, tmp_path, change):
    path = tmp_path / 'large.dewy'
    path.write_text(f'''
replace = (@x:int value:int):>void => {{ x = value }}
later = (value:int @x:int):>void => {{ x = value }}
scale = (a:int32 b:int32 large:int):>int & no allocates => {{
    let derivative = a - b
    {change}
    derivative // 1000
}}
main = () => printl(scale(1 2 (1 << 80)))
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and "allocation exceeds" in text, text


def test_quotient_cost_reaches_editor(client, tmp_path):
    source = '''scale=(a:int):>int & no allocates => a // 1000
main=()=>printl(scale(1))
'''
    found = messages(client, tmp_path, source, later=True)
    assert any('allocation exceeds' in m and '`a // 1000` may allocate' in m for m in found), found
