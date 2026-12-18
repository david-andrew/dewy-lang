"""A global array keeps its literal length through element and field stores
(compiler/facts_routes.dewy fact_global_length, compiler/storage_place_checks.dewy).

`let cells=[Cell(10) Cell(20)]` with `cells[1].value+=1` in a function lost its length: any
write in a function, or any `@` lend, cleared it, so `cells[1]` needed a check. The checker
now records a separate `resized` flag (compiler/checker_state.dewy) for writes and lends of
the global whole; an element or field store, `loop @x in g`, or a lend of one element leaves
it (compiler/checker_narrow_writes.dewy alias_global_whole tells an element alias from the
whole), and the parallel checker's snapshot (compiler/pcheck_drive.dewy) includes it. A
replacement in a function or at top level, a method that changes the length, an `@` lend of
the whole, an unpacking assignment, a closure's replacement, a raw address and a write from
another module still lose it; an inner array's length is never claimed.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.test_habit_warnings import check_source, run_source

READ2 = 'read=():>int64=>g[2]\n'
ACCEPTED = {
    'element_in_function': (
        'let g:array<int64>=[10 20 30]\nset=(v:int64):>void=>{g[0]=v}\n' + READ2 + 'set(5)\nprintl(read())\n', '30'),
    'field_of_element': (
        'Cell:type=[value:int64]\nlet cells=[Cell(10) Cell(20)]\n'
        'bump=():>void=>{cells[1].value+=1}\nread=():>int64=>cells[1].value\nbump()\nprintl(read())\n', '21'),
    'element_at_top_level': (
        'let g:array<int64>=[10 20 30]\ng[2]=22\n' + READ2 + 'printl(read())\n', '22'),
    'element_loop': (
        'let g:array<int64>=[1 2 3]\nzero=():>void=>{loop @x in g {x=0}}\n' + READ2 + 'zero()\nprintl(read())\n', '0'),
    'element_lend': (
        'let g:array<int64>=[10 20 30]\nbump=(@x:int64):>void=>{x+=1}\n' + READ2 + 'bump(@g[2])\nprintl(read())\n', '31'),
}
REJECTED = {
    'replaced_in_function': 'let g:array<int64>=[10 20 30]\nreset=():>void=>{g=[1]}\n' + READ2 + 'reset()\nprintl(read())\n',
    'replaced_at_top_level': 'let g:array<int64>=[10 20 30]\ng=[1]\n' + READ2 + 'printl(read())\n',
    'popped': 'let g:array<int64>=[10 20 30]\ndrop=():>void=>{if g.length >? 0 {g.pop();}}\n' + READ2 + 'drop()\nprintl(read())\n',
    'cleared': 'let g:array<int64>=[10 20 30]\nclear=():>void=>{g.clear()}\n' + READ2 + 'clear()\nprintl(read())\n',
    'lent': ('let g:array<int64>=[10 20 30]\ndrop=(@xs:array<int64>):>void=>{if xs.length >? 0 {xs.pop();}}\n'
             + READ2 + 'drop(@g)\nprintl(read())\n'),
    'unpacked': ('let g:array<int64>=[10 20 30]\nswap=():>void=>{let ys:array<int64>=[1] let x=0 [g x]=[ys 2] printl(x)}\n'
                 + READ2 + 'swap()\nprintl(read())\n'),
    'closure': 'let g:array<int64>=[10 20 30]\nrun=():>void=>{let f=()=>{g=[1]} f()}\n' + READ2 + 'run()\nprintl(read())\n',
    'string': 'let s="abc"\ncut=():>void=>{s="a"}\nread=()=>s[2]\ncut()\nprintl(read())\n',
    'raw_address': 'let g:array<int64>=[10 20 30]\npoke=():>void=>$unsafe {let p=g.data() p[0]+=1}\n' + READ2 + 'poke()\nprintl(read())\n',
    'inner_length': ('let g:array<array<int64>>=[[1] [2]]\ngrow=():>void=>{g[0].push(5)}\n'
                     'read=():>int64=>g[0][1]\ngrow()\nprintl(read())\n'),
}
MODULE = 'let g:array<int64>=[10 20 30]\n' + READ2


def test_element_writes_keep_global_length(compiler, tmp_path):
    for name, (source, want) in ACCEPTED.items():
        res = run_source(compiler, tmp_path, f'{name}.dewy', source)
        assert res.returncode == 0, (name, res.stderr)
        assert res.stdout.strip() == want, (name, res.stdout)


def test_resizing_writes_lose_global_length(compiler, tmp_path):
    for name, source in REJECTED.items():
        res = check_source(compiler, tmp_path, f'{name}.dewy', source)
        assert res.returncode != 0, name
        assert 'cannot prove index is in bounds' in res.stderr, (name, res.stderr)


def test_other_module_writes(compiler, tmp_path):
    (tmp_path / 'gm.dewy').write_text(MODULE)
    kept = run_source(compiler, tmp_path, 'element.dewy',
                      'from p"gm.dewy" import (g read)\nset=():>void=>{g[0]=1}\nset()\nprintl(read())\n')
    assert kept.returncode == 0 and kept.stdout.strip() == '30', kept.stderr
    for name, body in [('replace', '{g=[1]}'), ('pop', '{if g.length >? 0 {g.pop();}}')]:
        res = check_source(compiler, tmp_path, f'{name}.dewy',
                           f'from p"gm.dewy" import (g read)\ncut=():>void=>{body}\ncut()\nprintl(read())\n')
        assert res.returncode != 0, name
        assert 'cannot prove index is in bounds' in res.stderr, (name, res.stderr)
