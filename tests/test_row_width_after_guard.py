"""A row width belongs to the captured count and to the rows produced on that trip."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


WRITES = {
    'unchanged': '',
    'borrow': 'replace(@TARGET)',
    'callee': 'forward(@TARGET)',
    'private_capture': '''let old = TARGET
        let f = ($capture old):>Item => { old = BAD; old }
        TARGET = f()''',
    'shared_capture': '''let f = ($capture @ROOT):>void => { GUARDED_WRITE }
        f()''',
    'function_value': '''let f:<(@v:Item):>void> = @replace
        f(@TARGET)''',
    'unpack': '''let other = 0
        let pair:[Item int] = [BAD 1]
        [TARGET other] = pair''',
    'defer': 'deferred(@TARGET)',
    'place_loop': '''let choices:array<Item> = [TARGET]
        loop @choice in choices { choice = BAD }
        TARGET = choices[0]''',
    'copy_between_writes': '''let old = TARGET
        TARGET = BAD
        let saved = TARGET
        TARGET = old
        TARGET = saved''',
    'later_argument': 'later(READ @TARGET)',
}


def program(subject, path):
    row = subject == 'row'
    item = 'array<string>' if row else 'int'
    bad = 'empty()' if row else ('0' if subject == 'in_loop' else '2')
    target = 'rows[1]' if row else 'w'
    root = 'rows' if row else 'w'
    guarded = 'if rows.length >? 1 { rows[1] = BAD }' if row else 'w = BAD'
    write = (WRITES[path].replace('GUARDED_WRITE', guarded).replace('ROOT', root)
             .replace('TARGET', target).replace('BAD', bad)
             .replace('READ', 'rows[1].length' if row else 'w'))
    if row and path == 'place_loop':
        write = 'loop @row in rows { row = empty() }'
    if row and path == 'unpack':
        write = '''let other = 0
            let pair:[array<Item> int] = [[empty() empty()] 1]
            [rows other] = pair'''
    helpers = f'''
Item:type = {item}
empty = ():>array<string> => []
replace = (@v:Item):>void => {{ v = {bad} }}
forward = (@v:Item):>void => {{ replace(@v) }}
later = (ignored:int @v:Item):>void => {{ replace(@v) }}
deferred = (@v:Item):>void => {{ defer {{ v = {bad} }} }}
'''
    if subject == 'in_loop':
        body = f'''let rows = [loop _ in [0..h) {{
            let row = fill("." w)
            {write}
            row
        }}]
        if initial <? 2 or h <? 2 return "#"'''
    else:
        body = f'''let rows = [loop _ in [0..h) fill("." w)]
            if h <? 2 return "#"
            {write}
            if w <? 2 or rows.length <? 2 return "#"'''
    return helpers + f'''
cell = (initial:int h:int):>string => {{
    let w = initial
    {body}
    return rows[1][1]
}}
main = () => printl(cell({0 if subject == "width" else 2} 2))
'''


@pytest.mark.parametrize('path', WRITES)
@pytest.mark.parametrize('subject', ['width', 'row', 'in_loop'])
def test_row_width_versions(compiler, tmp_path, subject, path):
    source = tmp_path / 'width.dewy'
    source.write_text(program(subject, path))
    run = subprocess.run([compiler, 'check', source], text=True, capture_output=True, timeout=patience(30))
    if path == 'unchanged':
        assert run.returncode == 0, run.stderr
    else:
        assert run.returncode != 0 and 'return rows[1][1]' in run.stderr, run.stderr
        assert 'rows[1].length >? 1' in run.stderr, run.stderr
