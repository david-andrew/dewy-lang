"""compiler/facts_global_updates.dewy: a module integer's updates bound it when every update runs a bounded number of times."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_soft_runtime_preconditions import obligations
from tests.waiting import patience

BASE = '''$runtime_checks
let trace:int64=0
mark=(tag:int64):>int64=>{trace=trace*10+tag return tag}
twice=():>void=>{mark(4); mark(5);}
main=()=>{
    mark(1);
    mark(2);
    loop i in [0..3) {twice()}
    loop x in [7 8] {mark(3);}
    trace-=1
    printl(trace)
}
'''


def sites(compiler, tmp_path, source):
    return [line for line in obligations(compiler, tmp_path, source) if 'trace' in line]


def test_bounded_updates_prove(compiler, tmp_path):
    assert sites(compiler, tmp_path, BASE) == []
    counter = '''$runtime_checks
let counter=0
pair=():>array<int64 length=2>=>{counter+=1 return [counter 20]}
last=()=>{counter+=10 return counter}
main=()=>printl(pair() last())
'''
    assert obligations(compiler, tmp_path, counter) == []


@pytest.mark.parametrize('change', [
    # recursion: the call graph has a cycle
    ('    mark(2);\n', '    mark(2);\n    again()\n', 'again=():>void=>{mark(1); if trace <? 5 {again()}}\n'),
    # a function value: called through it, any number of times
    ('    mark(2);\n', '    let f:(x:int64:>int64)=@mark\n    f(2);\n', ''),
    # a callback passed to the program's own higher-order function
    ('    mark(2);\n', '    apply(@mark 2);\n', 'apply=(g:(x:int64:>int64) v:int64):>int64=>g(v)\n'),
    # a lambda calling the writer
    ('    mark(2);\n', '    let h=(x:int64):>int64=>mark(1)\n    h(0);\n', ''),
    # a write inside a lambda
    ('    mark(2);\n', '    let bump=():>void=>{trace=trace*10+1}\n    bump()\n', ''),
    # a loop whose trip count is not a literal
    ('loop i in [0..3)', 'loop i in [0..args().length)', ''),
    ('loop i in [0..3) {twice()}', 'loop trace <? 1000 {twice()}', ''),
    # an argument that is not a literal
    ('    mark(1);\n', '    mark(int64(args().length));\n', ''),
    # more updates than int64 holds
    ('loop i in [0..3)', 'loop i in [0..30)', ''),
    # a top-level write after the declaration, counted once like any other
    ('main=()=>{', 'trace=4000000000000000000\nmain=()=>{', ''),
    # module initialization calling the writer in an unbounded loop
    ('main=()=>{', 'let early=[loop i in [0..args().length) mark(1)]\nmain=()=>{', ''),
])
def test_unbounded_updates_keep_the_check(compiler, tmp_path, change):
    old, new, extra = change
    assert BASE.count(old) == 1
    src = BASE.replace(old, new) + extra
    assert any('trace*10 + ' in line for line in sites(compiler, tmp_path, src)), src


def test_parameter_written_in_the_body_is_not_its_callers_literal(compiler, tmp_path):
    src = BASE.replace('{trace=trace*10+tag', '{tag=tag*1000000 trace=trace*10+tag')
    assert any('trace*10 + tag' in line for line in sites(compiler, tmp_path, src))


def test_hooks_and_mutable_lends_keep_the_check(compiler, tmp_path):
    hook = '''$runtime_checks
let order:int64=0
Owner=type of [value:int64
    $__drop__=():>void=>{order=order*10+1}
]
main=()=>{
    {let xs:array<Owner length=3>=[Owner[1] Owner[2] Owner[3]]}
    printl(order)
}
'''
    assert any('order*10 + 1' in line for line in obligations(compiler, tmp_path, hook))
    lend = BASE.replace('    mark(2);\n', '    poke(@trace)\n') + 'poke=(@x:int64):>void=>{x=int64.max}\n'
    assert any('trace*10 + ' in line for line in sites(compiler, tmp_path, lend))


def run(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    binary = tmp_path / 'main'
    built = subprocess.run([compiler, 'build', path, '-o', binary], capture_output=True, text=True,
                           timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    return subprocess.run([binary], capture_output=True, text=True, timeout=patience(60))


def test_values_and_init_order(compiler, tmp_path):
    ran = run(compiler, tmp_path, BASE)
    assert ran.returncode == 0 and ran.stdout.strip() == '1245454532'
    # an initializer after the declaration runs its writer once
    late = BASE.replace('let trace:int64=0\n', 'let trace:int64=7\nlet late=mark(9)\n')
    assert sites(compiler, tmp_path, late) == []
    ran = run(compiler, tmp_path, late)
    assert ran.returncode == 0 and ran.stdout.strip() == '791245454532'
    # one before it may not run the writer at all: the global has no value yet
    early = BASE.replace('let trace:int64=0\n', 'let early=mark(9)\nlet trace:int64=7\n')
    path = tmp_path / 'main.dewy'
    path.write_text(early)
    checked = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(120))
    assert checked.returncode != 0 and 'before it has its value' in checked.stdout + checked.stderr


def test_refused_updates_still_trap(compiler, tmp_path):
    ran = run(compiler, tmp_path, BASE.replace('loop i in [0..3)', 'loop i in [0..30)'))
    assert ran.returncode == 101, ran.stdout + ran.stderr


def test_a_write_from_another_module_counts(compiler, tmp_path):
    lib = '''$runtime_checks
let counter:int64=0
bump=():>void=>{counter=counter*10+1}
'''
    src = '''$runtime_checks
from p"lib.dewy" import (counter bump)
main=()=>{
    bump()
    counter=counter*1000+int64(args().length)
    bump()
    printl(counter)
}
'''
    assert any('counter*10 + 1' in line for line in obligations(compiler, tmp_path, src, lib))
    plain = src.replace('    counter=counter*1000+int64(args().length)\n', '')
    assert obligations(compiler, tmp_path, plain, lib) == []
