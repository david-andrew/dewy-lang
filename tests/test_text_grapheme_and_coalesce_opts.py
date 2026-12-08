"""Regression tests for text-class/grapheme/join fast paths, owned coalesce move, and tagged-int lowering."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_text_class_ascii_and_unicode(compiler, tmp_path, flags):
    src = tmp_path / 'text_class.dewy'
    src.write_text('''
main = ():>void => {
    $runtime_assert("a".is_alpha)
    $runtime_assert("Z".is_alpha)
    $runtime_assert(not "5".is_alpha)
    $runtime_assert("5".is_digit)
    $runtime_assert(not "a".is_digit)
    $runtime_assert(" ".is_space)
    $runtime_assert("\\t".is_space)
    $runtime_assert("\\r\\n".is_space)
    $runtime_assert("\\u001c\\u001d\\u001e\\u001f".is_space)
    $runtime_assert(not "x".is_space)
    $runtime_assert("a5Z".is_alnum)
    $runtime_assert(not "a 5".is_alnum)
    $runtime_assert(not "".is_alpha)
    $runtime_assert(not "".is_digit)
    $runtime_assert(not "".is_space)
    $runtime_assert(not "".is_alnum)
    $runtime_assert("e\\u0301".is_alpha)
    $runtime_assert("cafe\\u0301".is_alpha)
    $runtime_assert(not "!\\u0301".is_alpha)
    $runtime_assert(not "\\r\\n\\u0301".is_space)
    $runtime_assert("क\\u094dष".is_alpha)
    printl"ok"
}
''')
    out = tmp_path / 'text_class'
    built = subprocess.run([compiler, 'build', str(src), '-o', str(out), *flags], capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(out)], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == 'ok'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_graphemes_immortal_ascii_join_and_comptime(compiler, tmp_path, flags):
    src = tmp_path / 'graphemes_join.dewy'
    src.write_text('''
const ct_chars = "abc".chars
const ct_join = ["x" "y" "z"].join("-")
const ct_join_empty = ["h" "i"].join
const ct_slice = "abcdefgh"[2..6)

main = ():>void => {
    $runtime_assert(ct_chars.length =? 3 and ct_chars[1] =? "b")
    $runtime_assert(ct_join =? "x-y-z")
    $runtime_assert(ct_join_empty =? "hi")
    $runtime_assert(ct_slice =? "cdef")

    let s = "ab\\r\\ncafe\\u0301🇺🇸🇺🇸日本語🎉z"
    let cs = s.chars
    $runtime_assert(cs.length =? 14)
    $runtime_assert(cs[0] =? "a" and cs[1] =? "b" and cs[2] =? "\\r\\n")
    $runtime_assert(cs[6] =? "e\\u0301" and cs[7] =? "🇺🇸" and cs[8] =? "🇺🇸")
    $runtime_assert(cs[9] =? "日" and cs[10] =? "本" and cs[11] =? "語" and cs[12] =? "🎉" and cs[13] =? "z")
    $runtime_assert(cs.join =? s)
    $runtime_assert(cs.join("|") =? "a|b|\\r\\n|c|a|f|e\\u0301|🇺🇸|🇺🇸|日|本|語|🎉|z")

    # Mutating/appending a single-byte ASCII char must COW rather than touch rodata.
    let c = cs[0]
    c = "{c}!"
    $runtime_assert(c =? "a!")
    $runtime_assert(cs[0] =? "a")
    $runtime_assert("a".chars[0] =? "a")

    let empty_parts:array<string> = []
    $runtime_assert(empty_parts.join(",") =? "")
    $runtime_assert(["only"].join(",") =? "only")
    $runtime_assert(["" ""].join =? "")
    printl"ok"
}
''')
    out = tmp_path / 'graphemes_join'
    built = subprocess.run([compiler, 'build', str(src), '-o', str(out), *flags], capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(out)], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == 'ok'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_grapheme_seek_swar_boundaries(compiler, tmp_path, flags):
    src = tmp_path / 'seek_swar.dewy'
    src.write_text('''
main = ():>void => {
    # Combining mark immediately after an 8-byte ASCII SWAR chunk.
    let comb = "abcdefgh\\u0301xyz"
    $runtime_assert(comb.length =? 11)
    $runtime_assert(comb[7] =? "h\\u0301")
    $runtime_assert(comb[8] =? "x")
    $runtime_assert(comb[0..8) =? "abcdefgh\\u0301")
    $runtime_assert(comb[7..10) =? "h\\u0301xy")
    $runtime_assert(comb.get(7) =? "h\\u0301")
    $runtime_assert(comb.get(11) is? none)

    # Mixed Unicode prefix followed by long ASCII tail (resumes SWAR inside slow seek).
    let mixed = "# header café\\r\\n((12 + 34) * (56 - 7) - 89) / 5 + 3 ^ 4\\r\\n"
    $runtime_assert(mixed[14..16) =? "((")
    $runtime_assert(mixed[16..18) =? "12")
    $runtime_assert(mixed[21..23) =? "34")
    $runtime_assert(mixed[28..30) =? "56")
    $runtime_assert(mixed[33..34) =? "7")
    $runtime_assert(mixed[38..40) =? "89")

    let rebuilt:array<string> = []
    loop ch in comb { rebuilt.push(ch) }
    $runtime_assert(rebuilt.join =? comb)
    printl"ok"
}
''')
    out = tmp_path / 'seek_swar'
    built = subprocess.run([compiler, 'build', str(src), '-o', str(out), *flags], capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(out)], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == 'ok'


@pytest.mark.parametrize('flags', [[], ['--release']], ids=['default', 'release'])
def test_coalesce_owned_aggregate_and_plain_math_int(compiler, tmp_path, flags):
    src = tmp_path / 'coalesce_math.dewy'
    src.write_text('''
Tok:type = [kind:string text:string num:int pos:int64]

main = ():>void => {
    let toks = [
        Tok[kind="num" text="123" num=123 pos=0]
        Tok[kind="+" text="+" num=0 pos=4]
        Tok[kind="big" text="huge" num=1000000000000000000000000000000 pos=6]
    ]
    let sum:int = 0
    loop r in [0..50) {
        let t0 = toks.get(0) ?? Tok[kind="eof" text="" num=0 pos=-1]
        let t2 = toks.get(2) ?? Tok[kind="eof" text="" num=0 pos=-1]
        let tm = toks.get(99) ?? Tok[kind="eof" text="miss" num=7 pos=-1]
        $runtime_assert(t0.text =? "123" and t2.kind =? "big" and tm.text =? "miss")
        sum += t0.num + tm.num
    }
    $runtime_assert(sum =? 6500)

    # Plain-RHS math int borrow on array elements, including int64.min and bigints.
    let xs:array<int> = [0 1 (-9223372036854775808) 1000000000000000000000000000000]
    $runtime_assert(xs[0] + 1 =? 1)
    $runtime_assert(xs[1] + 2 =? 3)
    $runtime_assert(xs[2] + 1 =? -9223372036854775807)
    $runtime_assert(xs[2] - 1 =? -9223372036854775809)
    $runtime_assert(xs[3] + 1 =? 1000000000000000000000000000001)
    $runtime_assert(xs[2] <? xs[0] and xs[3] >? xs[1])
    printl"ok"
}
''')
    out = tmp_path / 'coalesce_math'
    built = subprocess.run([compiler, 'build', str(src), '-o', str(out), *flags], capture_output=True, text=True)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(out)], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == 'ok'
