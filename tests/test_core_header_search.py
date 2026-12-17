"""facts_slice_prep marks text search demand in facts.jo.
facts_capture validates each snapshot of the bytes, interval and collection.
facts_routes invalidates the array on element stores.
"""
from pathlib import Path
import re

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.test_core_vm_arity import WRITES


SOURCE = (Path(__file__).parent / 'cases/provergaps17/header.dewy').read_text()
BAD = r'"\u{600}:"'
BOUNDS = 'length >=? i + 1'


@pytest.mark.parametrize('old,new', [
    ('loop b in (s as array<uint8>)', 'loop b in b"abc"'),
    ('loop b in (s as array<uint8>)', 'loop b in (s as array<uint8>)[..0)'),
    ('b >? 126', 'b >? 230'),
    ('b <? 32 or ', ''),
    ('return ""', 'break'),
    ('return ""', 'continue'),
    ('if b <? 32', 'b = 65; if b <? 32'),
    ('if b <? 32', 'if b >? 126 continue; if b <? 32'),
    ('if b <? 32', 'if b >? 126 break; if b <? 32'),
    ('if b <? 32', 'if b >? 126 s = '+BAD+'; if b <? 32'),
    ('s.find(":")', 's.find("")'),
    ('s[i+1..]', 's[i+2..]'),
    ('let i = s.find', 's = '+BAD+'; let i = s.find'),
])
def test_incomplete_validation(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), 's[i +')


@pytest.mark.parametrize('old,new', [
    ('let c = buf[pos]', 'let c = buf[0]'),
    ('c >? 126', 'c >? 230'),
    ('c <? 32', 'c <? 10'),
    ('c <? 32 or', 'c <? 32 and'),
    ('if c <? 32', 'if c >? 126 break; if c <? 32'),
    ('if c <? 32', 'if c >? 126 { pos += 1; continue }; if c <? 32'),
    ('pos += 1', 'pos += 2'),
    ('start..pos)', 'start..pos]'),
    ('start..pos)', 'start..]'),
    ('start..pos)', '0..pos)'),
    ('start..pos)', 'start..pos+1)'),
    ('?? return\n        pos', '?? '+BAD+'\n        pos'),
    ('lines:array<string> = []', 'lines:array<string> = ["first" '+BAD+']'),
    ('lines.push(line)', 'lines.push('+BAD+'); lines.push(line)'),
    ('lines.push(line)', 'lines.push(line); lines.push('+BAD+')'),
    ('lines.push(line)', 'lines.extend(['+BAD+']); lines.push(line)'),
    ('lines.push(line)', 'defer lines.push('+BAD+')\n        lines.push(line)'),
    ('lines.push(line)', 'lines.push(line); lines.extend(lines); lines.push('+BAD+')'),
    ('lines.push(line)', 'if lines.length >? 0 { lines[0] = '+BAD+' }; lines.push(line)'),
    ('lines.push(line)', 'loop @v in lines { v = '+BAD+' }; lines.push(line)'),
    ('if lines.length', 'lines.push('+BAD+'); if lines.length'),
    ('if lines.length', 'loop @v in lines { v = '+BAD+' }; if lines.length'),
    ('loop line in lines', 'if lines.length <? 2 return\n    lines[1] = '+BAD+'; loop line in lines'),
    ('loop line in lines', 'let copied = lines; copied.push('+BAD+'); loop line in copied'),
])
def test_invalid_scan(compiler, tmp_path, old, new):
    headers = 'headers = ' + SOURCE.split('headers = ')[1].split('printl(value')[0]
    assert old in headers
    rejected(compiler, tmp_path, headers.replace(old, new, 1) + 'headers([])', BOUNDS)


@pytest.mark.parametrize('subject,ty,bad,before', [
    ('s', 'string', BAD, 'let i = s.find'),
    ('buf', 'array<uint8>', BAD+' as array<uint8>', 'let line = buf'),
    ('pos', 'int', '5', 'let line = buf'),
    ('start', 'int', '0', 'let line = buf'),
    ('line', 'string', BAD, 'lines.push(line)'),
    ('lines', 'array<string>', '["first" '+BAD+']', 'if lines.length'),
])
@pytest.mark.parametrize('write', WRITES)
def test_changed_subject(compiler, tmp_path, subject, ty, bad, before, write):
    source = SOURCE.split('single = ')[0]+'printl(value("x"))' if subject == 's' else (
        'headers = ' + SOURCE.split('headers = ')[1].split('printl(value')[0]+'headers([])')
    intro = f'''Value:type = {ty}
let {subject}:Value = {bad}
hidden = ():>void => {{ {subject} = {bad} }}
replace = (@v:Value) => {{ v = {bad} }}
late = (_old:Value @v:Value) => replace(@v)
'''
    if subject in ('s', 'buf'):
        source = source.replace(f'({subject}:{ty}) => {{', f'(input:{ty}) => {{\n    let {subject} = input')
    if write == 'global':
        source = source.replace(f'let {subject} =', f'{subject} =')
        if subject == 'lines':
            source = source.replace('let lines:array<string> =', 'lines =')
        write = 'hidden()'
    write = re.sub(r'\bx\b', subject, write).replace('bad', bad).replace('words.length >=? 0', 'true')
    if subject in ('buf', 'pos', 'start'):
        # Establish slice bounds separately even for unknown replacements.
        # Only the subsequent search should fail.
        source = source.replace('let start =', 'if pos <? 0 return\n        let start =')
        write += '; if start <? 0 or pos <? start or pos >? buf.length return\n        '
    else:
        write += '; '
    rejected(compiler, tmp_path, intro + source.replace(before, write+before, 1), BOUNDS)


def test_no_first_line(compiler, tmp_path):
    rejected(compiler, tmp_path, SOURCE.replace('if lines.length <? 1 return', ''), 'lines.length >=? 1')


@pytest.mark.parametrize('write', [
    'a[1] = bad', 'let p = @a[1]; p = bad', 'change(@a[1])', 'later(a[1] @a[1])',
    'let f = @change; f(@a[1])', 'if true { defer change(@a[1]) }',
    'let f = ($capture @a) => { a[1] = bad }; f()',
    'let f = ($capture a) => { a[1] = bad; a }; a = f()',
    'let other = [bad]; [a other] = [other a]', 'loop @v in a { v = bad }',
    'let copy = a; copy[1] = bad; a = copy', 'a.extend(a); a[2] = bad', 'global',
])
def test_element_replacement(compiler, tmp_path, write):
    source = '''change = (@v:string) => { v = bad }
later = (_old:string @v:string) => change(@v)
inspect = () => {
    let a = ["host:a" "name:b"]
    # write
    loop line in a {
        let i = line.find(":") ?? return
        printl(line[i+1..])
    }
}
inspect()
'''
    if write == 'global':
        source = 'let a = ["a" "b"]\nhidden = () => { a[1] = bad }\n' + source.replace('let a =', 'a =')
        write = 'hidden()'
    rejected(compiler, tmp_path, source.replace('# write', write).replace('bad', BAD), BOUNDS)
