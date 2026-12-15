"""Whole-program release constant-global & closure devirtualization tests."""
import re
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _build_and_run(compiler_bin, tmp_path, name, source, ext='dewy', release=False):
    src = tmp_path / f'{name}.{ext}'
    exe = tmp_path / f'{name}_{"rel" if release else "dbg"}'
    src.write_text(source)
    cmd = [compiler_bin, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return exe, ran.stdout


def test_const_global_closure_struct_devirtualizes(compiler, tmp_path):  # noqa: F811
    source = r'''
$runtime_checks
Host:type=[
    add_fn:<(int64 int64):>int64>
    mul_fn:<(int64 int64):>int64>
    bias:int64=0
]

impl_add=(a:int64 b:int64):>int64=>a + b + 1
impl_mul=(a:int64 b:int64):>int64=>a * b

let g_host=Host(@impl_add @impl_mul 10)

work=(n:int64):>int64=>{
    let s:int64=0
    loop i in [0..n) {
        s=s + g_host.add_fn(i g_host.bias) + g_host.mul_fn(i 2)
    }
    s
}

main=():>void=>{
    printl("{work(50)}")
}
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'const_host', source, ext='dewy', release=False)
    rel_exe, rel_out = _build_and_run(compiler, tmp_path, 'const_host', source, ext='dewy', release=True)
    assert rel_out == dbg_out
    assert rel_out.strip() == '4225'
    dis = subprocess.run(['objdump', '-d', str(rel_exe)], capture_output=True, text=True, timeout=patience(30))
    if dis.returncode == 0:
        m = re.search(r'<work>:\n(.*?)(?:\n\n|\Z)', dis.stdout, re.S)
        assert m is not None, 'work symbol missing from release binary'
        assert 'call   *' not in m.group(1), f'expected devirtualized calls in work:\n{m.group(1)}'


def test_const_global_pointer_chain_devirtualizes(compiler, tmp_path):  # noqa: F811
    source = r'''
struct Host:
    add_fn: (int, int) -> int
    mul_fn: (int, int) -> int

struct Input:
    host: *Host
    bias: int

impl_add = (a: int, b: int) -> int: a + b + 1
impl_mul = (a: int, b: int) -> int: a * b

g_host = Host(impl_add, impl_mul)
g_input: Input

bind_host = (h: *Host, bias: int) -> int:
    g_input = Input(h, bias)
    1

_init_ok = bind_host(&g_host, 10)

@noinline
work = (n: int) -> int:
    s = 0
    loop i in [0..n):
        s = s + g_input.host[0].add_fn(i, g_input.bias) + g_input.host[0].mul_fn(i, 2)
    s

main = ():
    print("{work(50)}")
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'ptr_chain', source, ext='jo', release=False)
    rel_exe, rel_out = _build_and_run(compiler, tmp_path, 'ptr_chain', source, ext='jo', release=True)
    assert rel_out == dbg_out
    assert rel_out.strip() == '4225'
    dis = subprocess.run(['objdump', '-d', str(rel_exe)], capture_output=True, text=True, timeout=patience(30))
    if dis.returncode == 0:
        m = re.search(r'<work>:\n(.*?)(?:\n\n|\Z)', dis.stdout, re.S)
        assert m is not None, 'work symbol missing from release binary'
        assert 'call   *' not in m.group(1), f'expected devirtualized calls in work:\n{m.group(1)}'


def test_mutated_global_closure_not_propagated(compiler, tmp_path):  # noqa: F811
    source = r'''
f1 = (x: int) -> int: x + 1
f2 = (x: int) -> int: x * 10
g_cb: (int) -> int = f1

@noinline
swap_cb = ():
    g_cb = f2

@noinline
call_cb = (x: int) -> int: g_cb(x)

main = ():
    a = call_cb(4)
    swap_cb()
    b = call_cb(4)
    print("{a} {b}")
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'mut_cb', source, ext='jo', release=False)
    _, rel_out = _build_and_run(compiler, tmp_path, 'mut_cb', source, ext='jo', release=True)
    assert dbg_out.strip() == '5 40'
    assert rel_out == dbg_out


def test_init_order_read_before_later_global_init(compiler, tmp_path):  # noqa: F811
    source = r'''
struct Box:
    f: (int) -> int
    tag: int

f_real = (x: int) -> int: x + 100
f_init = (x: int) -> int: x + 1

later_box = Box(f_init, 7)

@noinline
read_tag = () -> int: later_box.tag

early_seen = read_tag()

rebind = () -> int:
    later_box = Box(f_real, 99)
    1

_did_rebind = rebind()

main = ():
    after_seen = read_tag()
    v = later_box.f(5)
    print("{early_seen} {after_seen} {v}")
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'init_order', source, ext='jo', release=False)
    _, rel_out = _build_and_run(compiler, tmp_path, 'init_order', source, ext='jo', release=True)
    assert dbg_out.strip() == '7 99 105'
    assert rel_out == dbg_out


def test_escaped_global_ptr_mutation_not_propagated(compiler, tmp_path):  # noqa: F811
    source = r'''
struct Ops:
    fn_: (int) -> int
    k: int

f_a = (x: int) -> int: x + 2
f_b = (x: int) -> int: x + 200

g_ops = Ops(f_a, 3)
g_ptr: *Ops

_bind = ():
    g_ptr = &g_ops

_init_ok = (_bind(), 1)

@noinline
mutate_via_ptr = (p: *Ops):
    p[0] = Ops(f_b, 42)

@noinline
run_ops = (x: int) -> int:
    g_ptr[0].fn_(x) + g_ptr[0].k

main = ():
    before = run_ops(5)
    mutate_via_ptr(g_ptr)
    after = run_ops(5)
    print("{before} {after}")
'''
    _, dbg_out = _build_and_run(compiler, tmp_path, 'esc_ptr', source, ext='jo', release=False)
    _, rel_out = _build_and_run(compiler, tmp_path, 'esc_ptr', source, ext='jo', release=True)
    assert dbg_out.strip() == '10 247'
    assert rel_out == dbg_out
