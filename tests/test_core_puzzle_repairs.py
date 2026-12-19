"""Check witness_nodes and witness_ops puzzle repairs in CLI, hover and source."""
import pytest

from tests.test_core_cursor_repair import check_repair


@pytest.mark.parametrize('args, setup, body, call, advice', [
    ('line:string', '', 'let [a b c] = line.split; printl(a)', '"a b c"', '$runtime_checks'),
    ('r:string', 'let regs = ["a" -> 1]', 'regs[r] += 1; printl(regs)', '"b"',
     'if r not in? regs panic("missing key")'),
    ('a:int', 'let x = a - 1', 'printl(17 % x)', '1', '$runtime_assert x not=? 0'),
    ('s:string i:int j:int', 'let xs = [loop c in s c]', 'printl((i + j) % xs.length); printl(xs[i]); printl(xs[j])', '"" 0 1',
     '$runtime_assert 0 <=? i <? xs.length and 0 <=? j <? xs.length'),
    ('b:Bell', '', 'printl(17 // b.period)', 'Bell[3]', '$runtime_assert b.period not=? 0'),
    ('ys:array<int>', '', 'printl(max(ys))', '[1]', '$runtime_assert ys.length >? 0'),
    ('s:string', 'let stack = [loop c in s c]', 'printl(stack.pop())', '""', '$runtime_assert stack.length >? 0'),
])
def test_insert_before_use(tmp_path, args, setup, body, call, advice):
    source = f'Bell:type = [period:int]\nf = ({args}) => {{\n    {setup}\n    {body}\n}}\nf({call})\n'
    check_repair(tmp_path, source, advice, source.replace(body, advice + '\n    ' + body))


def test_use_computed_key_once(tmp_path):
    source = '''f = (dirs:dict<string int> row:string) => {
    if row.is_empty return
    printl(dirs[row[0]])
}
f(["a" -> 1] "abc")
'''
    advice = 'dirs.get(row[0]) ?? panic("missing key")'
    check_repair(tmp_path, source, advice, source.replace('dirs[row[0]]', advice))
