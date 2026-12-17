"""facts_capture publishes key presence only on an empty validation result."""
from pathlib import Path
import re

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.test_core_vm_arity import WRITES


SOURCE = '''Book:type = [
    money:dict<string int>
    reason = (key:string) => {
        if key not in? money return "missing"
        ""
    }
]
exercise = (b:Book incoming:string) => {
    let book = b
    let key = incoming
    let status = book.reason(key)
    # before
    if not status.is_empty return
    # after
    book.money[key] += 1
    printl(book)
}
exercise(Book[["A" -> 1]] "A")
'''
GUARD = 'if key in? book.money'


INPUTS = [
    ('key', 'string', '"X"'), ('book.money', 'dict<string int>', 'dict<string int>()'),
    ('book', 'Book', 'Book[[]]'), ('status', 'string', '""'),
]

@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad,when', [
    (*item, when) for item in INPUTS for when in ('before', 'after')
    if item[0] != 'status' or when == 'before'
])
def test_changed_input(compiler, tmp_path, subject, ty, bad, write, when):
    source = SOURCE.replace('exercise =', f'''Value:type = {ty}
replace = (@v:Value) => {{ v = {bad} }}
late = (_old:Value @v:Value) => replace(@v)
exercise =''')
    if subject == 'status':
        source = source.replace(']] "A")', ']] "X")')
    if write == 'global':
        root = subject.split('.')[0]
        init = 'Book[[]]' if root == 'book' else '""'
        source = source.replace(f'let {root} =', f'{root} =').replace('exercise =',
            f'let {root} = {init}\nhidden = () => {{ {subject} = {bad} }}\nexercise =')
        write = 'hidden()'
    write = re.sub(r'\bx\b', subject, write).replace('bad', bad).replace('words.length >=? 0', 'true')
    write = write.replace('$capture @book.money', '$capture @book').replace('$capture book.money', '$capture book')
    if subject == 'book.money' and '[book.money other]' in write:
        write = 'let other = Book[[]]; [book other] = [other book]'
    source = source.replace('# '+when, write)
    rejected(compiler, tmp_path, source, GUARD)


@pytest.mark.parametrize('old,new', [
    ('return "missing"', 'return ""'),
    ('return "missing"', 'return key'),
    ('if key not', 'if key =? "X" return ""\n        if key not'),
    ('if key not', 'if key =? "X" { if key.is_empty return "bad"; return "" }\n        if key not'),
    ('if key not in?', 'if key in?'),
    ('if key not in?', 'if "A" not in?'),
    ('if key not in?', 'if not key.is_empty and key not in?'),
    ('if key not in? money return "missing"', 'let x = money.get(key) ?? return ""'),
    ('if key not in? money return "missing"', 'let x = money.get(key) ?? 1'),
    ('if key not in? money return "missing"', 'if key not in? money { money["other"] = 1 }'),
    ('if key not', 'key = "A"; if key not'),
    ('return "missing"', 'return "missing"\n        money = []'),
    ('return "missing"', 'return "missing"\n        defer money.clear()'),
    ('book.reason(key)', 'book.reason("A")'),
    ('if not status.is_empty', 'if status.is_empty'),
    ('if not status.is_empty', 'if status.length >? 1'),
    ('if not status.is_empty', 'if not status.is_empty and key.is_empty'),
    ('# after', 'book.money.clear()'),
    ('# after', 'let copy = book; copy.money = []; book = copy'),
    ('# after', 'let drop = book.money.pop(key)'),
    ('book.reason(key)', 'b.reason("A")'),
    ('book.reason(key)', 'b.reason("{incoming}A")'),
])
def test_wrong_predicate(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new).replace(']] "A")', ']] "X")'), GUARD)


@pytest.mark.parametrize('old,new', [
    ('return "unknown credit"', 'return ""'),
    ('return "unknown debit"', 'return ""'),
    ('return "duplicate"', 'return ""'),
    ('return "conflicting id"', 'return ""'),
    ('if t.credit not in?', 'if t.debit not in?'),
    ('balances.get(t.debit)', 'balances.get(t.credit)'),
    ('balances.get(t.debit)', 'balances.get(t.id)'),
    ('if t.credit not in? balances', 'if t.credit not in? seen'),
    ('balances.get(t.debit)', 'balances.get(t.id.lower)'),
    ('if not check(t)', 't.credit = "A"; if not check(e.command)'),
    ('balances[t.debit] -=', 't.debit = "X"; balances[t.debit] -='),
    ('balances[t.credit] +=', 't.credit = "X"; balances[t.credit] +='),
    ('balances[t.credit] +=', 'balances.clear(); balances[t.credit] +='),
    ('balances[t.credit] +=', 'balances[t.id] +='),
])
def test_wrong_field(compiler, tmp_path, old, new):
    src = (Path(__file__).parent / 'cases/provergaps17/balance.dewy').read_text()
    assert old in src
    rejected(compiler, tmp_path, src.replace(old, new, 1), 'in? balances')


@pytest.mark.parametrize('write', WRITES)
def test_validator_checks_a_changed_key(compiler, tmp_path, write):
    # The validator checks A, but the caller is about to charge X.
    helpers = '''replace = (@v:string) => { v = "A" }
late = (_old:string @v:string) => replace(@v)
'''
    source = SOURCE.replace(']] "A")', ']] "X")')
    if write == 'global':
        helpers += 'let chosen = "X"\nhidden = () => { chosen = "A" }\n'
        source = source.replace('if key not in?', 'hidden()\n        if chosen not in?')
    else:
        write = re.sub(r'\bx\b', 'key', write).replace('bad', '"A"').replace('words.length >=? 0', 'true')
        source = source.replace('if key not in?', write + '\n        if key not in?')
    rejected(compiler, tmp_path, helpers + source, GUARD)


@pytest.mark.parametrize('write', WRITES)
def test_changed_field(compiler, tmp_path, write):
    src = (Path(__file__).parent / 'cases/provergaps17/balance.dewy').read_text()
    helpers = '''replace = (@v:string) => { v = "X" }
late = (_old:string @v:string) => replace(@v)
'''
    if write == 'global':
        helpers += 'let t = Transfer["t" "A" "B" 1]\nhidden = () => { t.credit = "X" }\n'
        src = src.replace('let t = e.command', 't = e.command')
        write = 'hidden()'
    elif '[x other]' in write:
        write = 'let other = Transfer["t" "A" "X" 1]; [t other] = [other t]'
    else:
        write = re.sub(r'\bx\b', 't.credit', write).replace('bad', '"X"').replace('words.length >=? 0', 'true')
        write = write.replace('$capture @t.credit', '$capture @t').replace('$capture t.credit', '$capture t')
    src = src.replace('balances[t.credit] +=', write+'\n        balances[t.credit] +=')
    rejected(compiler, tmp_path, helpers + src, 'in? balances')
