"""facts_scanners and facts_capture prove only the successful, checked cursor step."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def refuse(compiler, tmp_path, code, read):
    path = tmp_path / 'cursor.dewy'
    path.write_text(code)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and ('cannot prove slice' in text or 'slice is not in bounds' in text) and read in text, text


@pytest.mark.parametrize('change', [
    'c.pos = -1', 'c.text = ""', 'c = Reader["" 1]', 'reset(@c)', 'later(1 @c)',
    'let f = @reset; f(@c)',
    'let tmp = c; let f = ($capture @tmp) => { tmp.pos = -1 }; f(); c = tmp',
    'if true { defer reset(@c) }',
    'let copy = c; copy.pos = -1; c = copy',
    'let other = Reader["" -1]; [c other] = [other c]',
    'let xs = [c]; loop @x in xs { x.pos = -1 }; c = xs[0]',
    'let xs = [c]; xs.extend(xs); c = xs[1]; c.pos = -1',
    'global', 'inclusive', 'false', 'deferred', 'overshoot', 'no_lower', 'no_upper',
])
def test_invalid_step(compiler, tmp_path, change):
    read = 'c.text[start..c.pos)'
    guard = 'c.pos <? 0 or c.pos >=? c.text.length'
    step, condition = 'c.pos += 1', 'not advance(@c)'
    if change == 'global':
        change = 'mutate()'
    elif change == 'inclusive':
        change, read = '', 'c.text[start..c.pos]'
    elif change == 'false':
        change, condition = '', 'advance(@c)'
    elif change == 'deferred':
        change, step = '', 'defer reset(@c)\n    c.pos += 1'
    elif change == 'overshoot':
        change, step = '', 'c.pos += 2'
    elif change == 'no_lower':
        change, guard = '', 'c.pos >=? c.text.length'
    elif change == 'no_upper':
        change, guard = '', 'c.pos <? 0 or c.pos >? c.text.length'
    refuse(compiler, tmp_path, f'''
Reader:type = [text:string pos:int64]
let r = Reader["x" 0]
mutate = ():>void => {{ r.pos = -1 }}
reset = (@x:Reader):>void => {{ x.pos = -1 }}
later = (_:int64 @x:Reader):>void => {{ reset(@x) }}
advance = (@c:Reader):>bool => {{
    if {guard} return false
    {step}
    true
}}
token = (@c:Reader):>string => {{
    let start = c.pos
    if {condition} return ""
    {change}
    {read}
}}
printl(token(@r))
''', read)


@pytest.mark.parametrize('variant', ['empty', 'fallback', 'custom', 'write', 'between', 'range'])
def test_fallback_may_match(compiler, tmp_path, variant):
    peek = 'c.text.get(c.pos) ?? ""'
    token = '"x"'
    predicate = '"a" <=? s <=? "z"'
    extra = between = ''
    if variant == 'empty':
        token = '""'
    elif variant == 'fallback':
        peek = 'c.text.get(c.pos) ?? "x"'
    elif variant == 'custom':
        peek = '"x"'
    elif variant == 'write':
        extra = 'c.text = ""'
    elif variant == 'between':
        between = 'c.pos = 0'
    else:
        predicate = '"" <=? s <=? "z"'
    test = 'letters(@c)' if variant == 'range' else f'eat(@c {token})'
    read = 'c.text[start..c.pos)'
    refuse(compiler, tmp_path, f'''
Reader:type = [text:string pos:int64]
peek = (c:Reader):>string => {peek}
eat = (@c:Reader t:string):>bool => {{
    if peek(c) not=? t return false
    {extra}
    c.pos += 1
    true
}}
letter = (s:string):>bool => {predicate}
letters = (@c:Reader):>bool => {{
    let before = c.pos
    loop letter(peek(c)) {{ c.pos += 1 }}
    c.pos >? before
}}
token = (@c:Reader):>string => {{
    let start = c.pos
    {between}
    if not {test} return ""
    {read}
}}
let c = Reader["x" 2]
printl(token(@c))
''', read)
