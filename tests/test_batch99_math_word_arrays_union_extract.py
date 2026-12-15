"""Focused regression tests for Batch 99 optimizations:
- emit_memeq zero-copy string fast path and single-branch len == 1 (including r8..r15).
- try_gen_union_extract_block zero-copy direct-move for or_throw and union ??,
  plus single-branch failure_coalescing for single-value unions.
- math_word_arrays raw int64 storage for local non-escaping bounded-step array<int>
  DP tables (and exact arbitrary-precision fallback for geometric/escaping/large-step/
  $no_assumed_bounds cases).
"""
import os
import subprocess

from tests.support import compiler  # noqa: F811 (fixture)


def _build_and_run(compiler, tmp_path, name, code, expected_stdout):
    src = tmp_path / f'{name}.dewy'
    src.write_text(code)
    def_bin = tmp_path / f'{name}_def'
    rel_bin = tmp_path / f'{name}_rel'
    for binary, flags in [(def_bin, []), (rel_bin, ['--release'])]:
        env = os.environ.copy()
        env['DEWY_EMIT_WORKERS'] = '1'
        built = subprocess.run(
            [compiler, 'build', src, '-o', binary, *flags],
            capture_output=True, text=True, env=env, timeout=60,
        )
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([def_bin], capture_output=True, text=True, timeout=15)
    r_rel = subprocess.run([rel_bin], capture_output=True, text=True, timeout=15)
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert r_def.stdout.strip() == expected_stdout
    return def_bin, rel_bin


def test_emit_memeq_strings_zero_copy_and_len1(compiler, tmp_path):  # noqa: F811
    code = '''
cmp_many = (a:string b:string c:string d:string e:string f:string g:string h:string):>int64 => {
    let score:int64 = 0
    if a =? b { score += 1 }
    if a =? c { score += 2 }
    if b =? d { score += 4 }
    if c =? e { score += 8 }
    if d =? f { score += 16 }
    if e =? g { score += 32 }
    if f =? h { score += 64 }
    if g =? a { score += 128 }
    if h =? b { score += 256 }
    score
}

main = ():>void => {
    let empty = ""
    let s1a = "x"
    let s1b = "y"
    let s1c = "{s1a}"
    let s2a = "ab"
    let s2b = "ac"
    let s8a = "abcdefgh"
    let s8b = "abcdefg!"
    let s20a = "0123456789abcdefghij"
    let s20b = "0123456789abcdefghiX"
    let u1 = "é"
    let u2 = "é"
    let r1 = cmp_many(s1a s1c s1b s1c s1b s1c s1a s1c)
    let r2 = cmp_many(empty "" s2a s2b s8a s8b s20a s20b)
    let r3 = if u1 =? u2 and s20a =? "{s20a}" and s20a not=? s20b and empty =? "" and s1a not=? empty { 1 } else { 0 }
    printl"{r1} {r2} {r3}"
}
'''
    _build_and_run(compiler, tmp_path, 'memeq_str', code, '477 1 1')


def test_union_extract_or_throw_and_coalesce(compiler, tmp_path):  # noqa: F811
    code = '''
ErrA:type = type of error & [code:int64 msg:string]
ErrB:type = type of error & [tag:string]

make_int = (s:string fail:int64):>int | ErrA | ErrB => {
    if fail =? 1 { return ErrA[code=7 msg="bad:{s}"] }
    if fail =? 2 { return ErrB[tag="tag:{s}"] }
    int(s) ?? 0
}

make_str = (s:string fail:bool):>string | ErrA => {
    if fail { return ErrA[code=9 msg="fail:{s}"] }
    "ok:{s}"
}

propagate_same = (s:string fail:int64 @log:array<string>):>int | ErrA | ErrB => {
    defer { log.push("defer:{s}") }
    let v = make_int(s fail) or_throw
    v + 1
}

propagate_cross = (s:string fail:bool):>int64 | ErrA => {
    let got = make_str(s fail) or_throw
    (got as array<uint8>).length
}

main = ():>void => {
    let log:array<string> = []
    let a = propagate_same("41" 0 @log)
    let b = propagate_same("100000000000000000000000000000" 0 @log)
    let c = propagate_same("x" 1 @log)
    let d = propagate_same("y" 2 @log)
    let e = propagate_cross("hello" false)
    let f = propagate_cross("boom" true)
    let g = int("100000000000000000000000000000") ?? 0
    let h = int("not_a_num") ?? -5
    let s_ok = make_str("world" false) ?? "fallback"
    let s_err = make_str("err" true) ?? "fallback"
    let sum_loop:int = 0
    loop item in ["10" "bad" "20" "30"] {
        let v = int(item) ?? continue
        sum_loop += v
    }
    let sa = if a is? int { "{a}" } else { "err" }
    let sb = if b is? int { "{b}" } else { "err" }
    let sc = if c is? ErrA { "{c.code}:{c.msg}" } else { "other" }
    let sd = if d is? ErrB { d.tag } else { "other" }
    let se = if e is? int64 { "{e}" } else { "err" }
    let sf = if f is? ErrA { "{f.code}:{f.msg}" } else { "other" }
    printl"{sa} {sb} {sc} {sd} {se} {sf}"
    printl"{g} {h} {s_ok} {s_err} {sum_loop} {log.length}"
}
'''
    expected = (
        "42 100000000000000000000000000001 7:bad:x tag:y 8 9:fail:boom\n"
        "100000000000000000000000000000 -5 ok:world fallback 60 4"
    )
    _build_and_run(compiler, tmp_path, 'union_extract', code, expected)


def test_math_word_arrays_dp_and_exact_fallbacks(compiler, tmp_path):  # noqa: F811
    code = '''
dp_edit = (a:string b:string):>int => {
    let ca = a.chars
    let cb = b.chars
    let m = ca.length
    let n = cb.length
    let prev:array<int> = []
    let curr:array<int> = []
    loop j in [0..n] {
        prev.push(j)
        curr.push(0)
    }
    loop i in [0..m) {
        curr[0] = i + 1
        loop j in [0..n) {
            let cost = if ca[i] =? cb[j] { 0 } else { 1 }
            let del = prev[j + 1] + 1
            let ins = curr[j] + 1
            let sub = prev[j] + cost
            let best = del
            if ins <? best { best = ins }
            if sub <? best { best = sub }
            curr[j + 1] = best
        }
        loop j in [0..n] {
            prev[j] = curr[j]
        }
    }
    prev[n]
}

dp_fill = (n:int64):>int => {
    let dp:array<int> = fill(0 n + 1)
    loop i in [1..n] {
        dp[i] = dp[i - 1] + 3
    }
    dp[n]
}

# Geometric growth MUST stay exact arbitrary-precision int.
dp_geometric = (n:int64):>int => {
    let dp:array<int> = []
    dp.push(1)
    loop i in [1..n] {
        dp.push(dp[i - 1] + dp[i - 1])
    }
    dp[n]
}

# Escaping array MUST stay exact arbitrary-precision int.
dp_escaping = ():>array<int> => {
    let dp:array<int> = []
    dp.push(10)
    dp.push(dp[0] + 1)
    dp
}

# Large step MUST stay exact arbitrary-precision int.
dp_large_step = ():>int => {
    let dp:array<int> = []
    dp.push(1)
    loop i in [0..3) {
        dp[0] = dp[0] + 100000000000000000000
    }
    dp[0]
}

main = ():>void => {
    let d1 = dp_edit("kitten" "sitting")
    let d2 = dp_edit("café" "cafe")
    let d3 = dp_fill(10)
    let g = dp_geometric(100)
    let esc = dp_escaping()
    let big = dp_large_step()
    printl"{d1} {d2} {d3} {esc[1]} {g} {big}"
}
'''
    expected = "3 1 30 11 1267650600228229401496703205376 300000000000000000001"
    _build_and_run(compiler, tmp_path, 'math_word_arrays', code, expected)
