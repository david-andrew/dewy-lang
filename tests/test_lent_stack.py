"""facts_lent_fields, facts_forgets and facts_summaries check every recursive return."""
import subprocess

import pytest

from tests.support import case_source, compiler  # noqa: F401


@pytest.mark.parametrize('write', [
    's.active.clear()',
    'erase(@s.active)',
    'let f = @erase; f(@s.active)',
    'let local = s; let f = ($capture @local):>void => { local.active.clear() }; f(); s = local',
    'let other = State[[] 0]; [s other] = [other s]',
    'defer { s.active.clear() }',
    'let rows = [s.active]; loop @r in rows { r.clear() }; s.active = rows[0]',
    'let saved = s; s.active.push(1); s = saved; s.active.clear()',
    's.active.extend(s.active)',
    's.active.extend(s.active); s.active.clear()',
    'late(s.visits @s.active)',
    's.active = from_global()',
    's.active = []',
    'loop i in [0..0] { s.active.clear() }',
])
def test_unbalanced_error_return(compiler, tmp_path, write):
    source = case_source('lent_stack/recursive')
    helpers = '''
erase = (@a:array<int>):>void => { a.clear() }
late = (_n:int @a:array<int>):>void => { erase(@a) }
let spare = [1]
from_global = ():>array<int> => { spare.clear(); spare }
'''
    source = source.replace('cell =', helpers + '\ncell =', 1)
    source = source.replace('return error"bad cell"', '{ ' + write + '\n        return error"bad cell" }')
    program = tmp_path / 'unbalanced.dewy'
    program.write_text(source)
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True)
    assert result.returncode and 'cannot prove assertion' in result.stderr, result.stderr


def test_failure_in_second_body_revokes_group(compiler, tmp_path):
    source = case_source('lent_stack/recursive').replace(
        'if depth <? 0 return error"negative"',
        'if depth <? 0 { s.active.clear(); return error"negative" }',
    )
    program = tmp_path / 'second_body.dewy'
    program.write_text(source)
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True)
    assert result.returncode and 'cannot prove assertion' in result.stderr, result.stderr
