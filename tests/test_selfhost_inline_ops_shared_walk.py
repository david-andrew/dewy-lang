"""inline_ops keeps a read-only walk that many small wrappers share out of those wrappers, so each
wrapper stays inlinable everywhere (types.dewy's prune and tkind around prune_var); a walk only a
few wrappers call is still taken into them."""
import re
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = '''Cell:type=[kind:uint8=0 next:int32=0 tag:int32=0]
W:type=int64<overflow='wrap'>
let cells:array<Cell>=[Cell[]]
chain_end=(c0:W):>int64=>$unsafe {
    let c=c0
    loop c not=? 0 and cells.ptr[c].kind =? 1 and cells.ptr[c].next not=? 0 {c=W(cells.ptr[c].next)}
    c
}
'''
WRAPPERS = [f'is_{k}=(c:W):>bool=>$unsafe {{if c not=? 0 and cells.ptr[c].kind =? 1 {{return cells.ptr[chain_end(c)].kind =? {k}}} cells.ptr[c].kind =? {k}}}\n'
            for k in range(2, 10)]


def program(count):
    tests = ''.join(f'    if is_{k}(c) {{s=s + {k}}}\n' for k in range(2, 2 + count))
    return (HEAD + ''.join(WRAPPERS[:count]) + 'summary=(c:int64):>W=>{\n    let s:W=0\n' + tests + '    s\n}\n'
            'main=():>void=>{\n'
            '    loop i in [0..8) {cells.push(Cell[kind=uint8(if i % 3 =? 0 {1} else {i % 7}) next=int32((i + 1) % 8) tag=int32(i)])}\n'
            '    printl(summary(3) + summary(6))\n}\n')


def release(compiler, tmp_path, count):
    source = tmp_path / f'walk{count}.dewy'
    source.write_text(program(count))
    binary = tmp_path / f'walk{count}'
    ir = subprocess.check_output([compiler, 'build', '--release', source, '--ir', '-o', binary],
                                 text=True, timeout=patience(60))
    functions = {fn.split()[0]: fn for fn in re.split(r'^fn ', ir, flags=re.M)[1:]}
    output = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30)).stdout
    return functions, output


def named(functions, stem):
    return [name for name in functions if re.fullmatch(rf'f_{stem}_\d+', name)]


def test_a_walk_eight_wrappers_share_stays_out_of_them(compiler, tmp_path):
    functions, output = release(compiler, tmp_path, 8)
    assert output == '7\n'
    # (every wrapper is taken into summary; only the walk is called)
    assert not [name for name in functions if re.fullmatch(r'f_is_\d+_\d+', name)], sorted(functions)
    [walk] = named(functions, 'chain_end')
    [summary] = named(functions, 'summary')
    calls = re.findall(r'\bcall .*imm=(\d+) ', functions[summary])
    assert len(calls) == 8 and len(set(calls)) == 1, functions[summary]
    assert 'loop' in functions[walk]


def test_a_walk_two_wrappers_call_is_taken_into_them(compiler, tmp_path):
    functions, output = release(compiler, tmp_path, 2)
    assert output == '2\n'
    assert not named(functions, 'chain_end'), sorted(functions)
    assert len([name for name in functions if re.fullmatch(r'f_is_\d+_\d+', name)]) == 2, sorted(functions)
