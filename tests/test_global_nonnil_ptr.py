"""lower_views: a unique array global that always holds storage skips `.ptr`'s empty case.

Each write path that can leave such a global empty (and nil) must keep the case: reading
the header through `.ptr` then finds the static empty array's length (0) rather than faulting.
"""
import re
import subprocess
from tests.support import compiler  # noqa: F401


def _run(compiler, tmp_path, src, release, modules=None):
    prog = tmp_path / 'prog.dewy'
    out_bin = tmp_path / ('rel_bin' if release else 'dbg_bin')
    prog.write_text(src)
    for name, text in (modules or {}).items():
        (tmp_path / name).write_text(text)
    cmd = [compiler, 'build', str(prog), '-o', str(out_bin), '--release' if release else '--debug']
    r = subprocess.run(cmd, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    run = subprocess.run([str(out_bin)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr + run.stdout
    return run.stdout.split()


HEADER = r'''
# (an array's header: its length is the word before its capacity, three words before its elements)
header_len=(p:ptr<int64>):>int64=>$unsafe (p - 3)[1]
'''


def test_global_nonnil_rejects_each_write_path(compiler, tmp_path):
    src = HEADER + r'''
let g_assign:array<int64>=[1 2 3]
let g_lent:array<int64>=[1 2 3]
let g_chain:array<int64>=[1 2 3]
let g_empty:array<int64>=[]

empty_it=(@a:array<int64>):>void=>{a=[]}
pass_on=(@a:array<int64>):>void=>{empty_it(@a)}

main=():>void=>{
    g_assign=[]
    printl(header_len($unsafe g_assign.ptr as ptr<int64>))
    empty_it(@g_lent)
    printl(header_len($unsafe g_lent.ptr as ptr<int64>))
    pass_on(@g_chain)
    printl(header_len($unsafe g_chain.ptr as ptr<int64>))
    printl(header_len($unsafe g_empty.ptr as ptr<int64>))
}
'''
    want = ['0', '0', '0', '0']
    assert _run(compiler, tmp_path, src, release=True) == want
    assert _run(compiler, tmp_path, src, release=False) == want


def test_global_nonnil_in_an_import_cycle(compiler, tmp_path):
    # (an import cycle whose other module reads the global through a function value while it
    # initializes: the cycle's statements run in dependency order, so it reads the elements)
    late = HEADER + r'''
from p"early.dewy" import (early)
let g_late:array<int64>=[1 2 3]
read_late=():>int64=>header_len($unsafe g_late.ptr as ptr<int64>)
seen_early=():>int64=>early
'''
    early = r'''
from p"late.dewy" import (read_late)
Reader:type=[read:(():>int64)]
let reader:Reader=Reader[@read_late]
let early:int64=reader.read()
'''
    src = r'''
from p"late.dewy" import (read_late seen_early)
main=():>void=>{
    printl(seen_early())
    printl(read_late())
}
'''
    modules = {'late.dewy': late, 'early.dewy': early}
    want = ['3', '3']
    assert _run(compiler, tmp_path, src, release=True, modules=modules) == want
    assert _run(compiler, tmp_path, src, release=False, modules=modules) == want


def test_global_nonnil_keeps_storage_through_methods(compiler, tmp_path):
    src = HEADER + r'''
let g_kept:array<int64>=[1 2 3]

shrink=(@a:array<int64>):>void=>{
    a.pop();
    a.truncate(1)
}
main=():>void=>{
    g_kept.clear()
    printl(header_len($unsafe g_kept.ptr as ptr<int64>))
    g_kept.push(7)
    g_kept.push(8)
    shrink(@g_kept)
    printl(header_len($unsafe g_kept.ptr as ptr<int64>))
    let v=4
    g_kept=[v 5]
    printl(header_len($unsafe g_kept.ptr as ptr<int64>))
}
'''
    want = ['0', '1', '2']
    assert _run(compiler, tmp_path, src, release=True) == want
    assert _run(compiler, tmp_path, src, release=False) == want
    # Only non-empty literals replace it, so its `.ptr` has no empty case.
    r = subprocess.run([compiler, 'build', str(tmp_path / 'prog.dewy'), '--release', '--ir', '-o', str(tmp_path / 'ir_bin')],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    body = re.search(r'^fn f_main[^\n]*\n(.*?)(?=^fn |\Z)', r.stdout, re.S | re.M)
    assert body, 'main not in the IR dump'
    assert not re.search(r' = select a=\d+ b=\d+ c=\d+ imm=1 ', body.group(1)), body.group(1)
