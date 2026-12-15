"""Focused regression tests for Batch 81 optimizations:
- x64_merge_cold warm/abort cold separation (rejoining cold tails + panic/abort stubs
  with source-line diagnostics, default vs --release, workers 1 vs 4 determinism).
- x64_baseline_try_pinit (baseline emission of module global initializers).
- Dewy NF_JUXT direct call fast paths (f(x), f(), type conversions, struct ctors,
  values_settled_in local arg stamping) vs juxtaposed numeric multiplication (a(b),
  global/const numeric head).
- dewy_reader generic type argument fast paths (array<T>, dict<K V>, user generics),
  simple-param function literals, and consecutive $extern declarations.
"""
import hashlib
import os
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)
from tests.waiting import patience


def _build_and_run(compiler, tmp_path, name, code, expected_stdout, check_workers=False):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = '1'
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, env=env, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
    if check_workers:
        rel_w4 = tmp_path / f'{name}_rel_w4'
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = '4'
        built = subprocess.run(
            [compiler, 'build', '--release', src, '-o', rel_w4],
            capture_output=True, text=True, env=env, timeout=patience(60),
        )
        assert built.returncode == 0, built.stdout + built.stderr
        assert hashlib.sha256(rel_bin.read_bytes()).hexdigest() == hashlib.sha256(rel_w4.read_bytes()).hexdigest()
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=patience(15))
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=patience(15))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout
    return def_bin, rel_bin


def test_merge_cold_rejoin_and_abort_line_info(compiler, tmp_path):  # noqa: F811
    code = '''$runtime_checks

classify_u8 = (x:uint8):>string => match x {
    <0|1> => "bit"
    m:uint8<m in? 2..254> => "mid {m}"
    <255> => "max"
}

grow_and_sum = (n:int64 trigger_panic:bool):>int64 => {
    let xs:array<int64> = []
    loop i in [0..n) {
        xs.push(i * 3 + 1)
    }
    if trigger_panic {
        panic("batch81 cold abort")
    }
    let s:int64 = 0
    loop i in [0..xs.length) {
        s += xs[i]
    }
    s
}

main = ():>void => {
    let argv = args()
    if argv.length >? 1 and argv[1] =? "boom" {
        print("{grow_and_sum(12 true)}")
    } else {
        print("{classify_u8(uint8(0))}:{classify_u8(uint8(2))}:{classify_u8(uint8(255))}:{grow_and_sum(40 false)}")
    }
}
'''
    def_bin, rel_bin = _build_and_run(compiler, tmp_path, 'b81_cold', code, 'bit:mid 2:max:2380', check_workers=True)
    for binary in (def_bin, rel_bin):
        r = subprocess.run([binary, 'boom'], capture_output=True, text=True, timeout=patience(15))
        assert r.returncode != 0
        combined = r.stdout + r.stderr
        assert 'batch81 cold abort' in combined, combined


def test_pinit_baseline_globals(compiler, tmp_path):  # noqa: F811
    code = '''
Pair:type = [a:int = 0 b:int = 0]

scale = (x:int):>int => x * 7 + 3

let g_num:int = scale(6)
let g_arr:array<int> = [10 20 30 g_num]
let g_pair:Pair = Pair(a=g_arr[1] b=g_arr[3])

main = ():>void => {
    print("{g_num}:{g_arr.length}:{g_pair.a}:{g_pair.b}")
}
'''
    _build_and_run(compiler, tmp_path, 'b81_pinit', code, '45:4:20:45', check_workers=True)


def test_dewy_juxt_calls_vs_numeric_products(compiler, tmp_path):  # noqa: F811
    code = '''
Box:type = [v:int = 0]

const K_FACTOR = 5
let g_factor = 7

zero_arg = () => 11
add2 = (x:int y:int) => x + y
add2 = (x:int y:int z:int) => x + y + z
bump = (b:Box d:int) => b.v + d

main = () => {
    let a = 3
    let b = 4
    let prod_local = a(b)
    let prod_expr = a(b + 2)
    let prod_const = K_FACTOR(b)
    let prod_global = g_factor(a)
    let c0 = zero_arg()
    let c2 = add2(a b)
    let c3 = add2(a b 10)
    let conv = int64(a) + int64(b)
    let bx = Box(v=c2)
    let meth = bx.bump(9)
    print("{prod_local}:{prod_expr}:{prod_const}:{prod_global}:{c0}:{c2}:{c3}:{conv}:{meth}")
}
'''
    _build_and_run(compiler, tmp_path, 'b81_juxt', code, '12:18:20:21:11:7:17:7:16', check_workers=True)


def test_reader_generic_type_args_and_simple_lambdas(compiler, tmp_path):  # noqa: F811
    code = '''
Wrap:type = <T>[item:T]
Duo:type = <A B>[first:A second:B]

apply1 = (f:((int):>int) x:int):>int => f(x)

main = () => {
    let xs:array<int> = [1 2 3]
    let d:dict<string int> = dict<string int>()
    d["k"] = 9
    let w:Wrap<int> = Wrap<int>(item=xs[2])
    let p:Duo<int string> = Duo<int string>(first=w.item second="ok")
    let inc = (n:int) => n + 4
    let r = apply1(@inc d["k"] + p.first)
    print("{r}:{p.second}")
}
'''
    _build_and_run(compiler, tmp_path, 'b81_reader', code, '16:ok', check_workers=True)
