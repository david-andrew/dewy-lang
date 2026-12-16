"""Guard the local slice comparisons in compiler/facts_lifecycle.dewy."""

import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


HEADER = '''Cursor:type = [start:int64<(>=? 0)> other:int64<(>=? 0)>]
move = (@c:Cursor):>void => { c.start = 2 }
later = (n:int64<(>=? 0)> @c:Cursor):>void => { c.start = n }
'''

WRITES = {
    'field': 'c.start = 2',
    'record': 'c = Cursor[2 0]',
    'endpoint': 'stop = -1',
    'alias': 'let held = @c\nheld.start = 2',
    'capture': 'let change = ($capture @c):>void => { c.start = 2 }\nchange()',
    'function_value': 'let change:<(@c:Cursor):>void> = @move\nchange(@c)',
    'unpack': 'let spare = 0\n[c spare] = [Cursor[2 0] 1]',
    'callee': 'move(@c)',
    'defer': 'if true { defer c.start = 2 }',
    'branch': 'if stop =? 1 { c.start = 2 }',
    'copy_between_writes': 'c.start = 2\nlet copy = c\nc.start = 0\nc = copy',
    'array_clear': 'xs.clear()',
    'self_extend': 'xs.clear()\nxs.extend(xs)',
    'later_argument': 'later(2 @c)',
}


def guarded(
    change='', *, lower='c.start', end='stop)', extra='',
    params='c:Cursor', args='Cursor[0 2]', data='[7 8]', stop=1,
):
    return HEADER + extra + f'''
read = ({params} xs:array<int64> stop:int64):>int64 => {{
    if stop <? c.start return 0
    if stop >? xs.length return 0
{indent(change, '    ')}
    return xs[{lower}..{end}.length
}}
main = () => printl(read({args} {data} {stop}))
'''


REJECTED = {name: guarded(change) for name, change in WRITES.items()}
REJECTED.update(
    other_field=guarded(lower='c.other'),
    inclusive_end=guarded(end='stop]', data='[7]'),
    global_call=guarded(
        'let ignored = quiet()',
        extra='let c = Cursor[0 2]\nquiet = ():>int64 => { c.start = 2; 0 }\n',
        params='pad:int64', args='0',
    ),
    place_loop=HEADER + '''
read = (cs:array<Cursor> xs:array<int64> stop:int64):>int64 => {
    loop @c in cs {
        if stop <? c.start return 0
        if stop >? xs.length return 0
        c.start = 2
        return xs[c.start..stop).length
    }
    return 0
}
main = () => printl(read([Cursor[0 2]] [7 8] 1))
''',
    empty=guarded(end='stop]', data='[]', stop=0),
)


def run_program(compiler, tmp_path, source, *args):
    path = tmp_path / 'program.dewy'
    path.write_text(source)
    return subprocess.run(
        [compiler, *args, path.name], cwd=tmp_path, text=True, capture_output=True, timeout=patience(60)
    )


@pytest.mark.parametrize('name', sorted(REJECTED))
def test_tier1_field_rejection(compiler, tmp_path, name):
    source = REJECTED[name]
    result = run_program(compiler, tmp_path, source, 'check')
    line = next(i for i, text in enumerate(source.splitlines(), 1) if 'return xs[' in text)
    assert result.returncode != 0, source
    errors = [text for text in result.stderr.splitlines() if ': error: ' in text]
    assert errors and errors[0].startswith(f'program.dewy:{line}:'), result.stderr
    assert 'cannot prove' in errors[0] or 'slice is not in bounds' in errors[0], result.stderr


@pytest.mark.parametrize('guard', ['stop <? c.start', 'c.start >? stop'])
def test_tier1_field_slice(compiler, tmp_path, guard):
    source = guarded().replace('stop <? c.start', guard)
    result = run_program(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == '1'
