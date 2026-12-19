"""A match arm joins literals with `|` as the existing grammar does, in or out of brackets
(compiler/dewy_reader.dewy):
- literals no one literal type holds, a boolean among them or text with integers
  (`true | false`, `<true|false>`, `"a" | 7`), are one pattern each in the arm
  (rd_dc_or_literals_at, rd_dc_or_literals);
- integers or texts, some in brackets and some bare (`<1> | 2`, `1 | <2>`), are the
  type `<1|2>` (rd_dc_angled_union_at, rd_dc_literal_union).
"""
import subprocess

from tests.support import compiler

SOURCE = '''both = (b:bool):>string => match b {
    true | false => "any"
}
both_angled = (b:bool):>string => match b {
    <true|false> => "any"
}
both_apart = (b:bool):>string => match b {
    <true> | <false> => "any"
}
once = (b:bool):>string => match b {
    true | true => "t"
    false => "f"
}
mixed = (s:string|int):>string => match s {
    "a" | 7 => "a7"
    <"b"|-8> => "b8"
    <"c"> | <9> => "c9"
    _ => "other"
}
ints = (x:int):>string => match x {
    <1> | 2 => "low"
    3 | <4> => "mid"
    <5> | 6 | <7> => "high"
    _ => "other"
}
texts = (s:string):>string => match s {
    <"x"> | "y" => "xy"
    _ => "other"
}
main = () => {
    printl(both(true) both(false) both_angled(false) both_apart(true) once(true) once(false))
    printl(mixed("a") mixed(7) mixed("b") mixed(-8) mixed("c") mixed(9) mixed("d") mixed(8))
    printl(ints(1) ints(2) ints(3) ints(4) ints(5) ints(6) ints(7) ints(8))
    printl(texts("x") texts("y") texts("z"))
}
'''


def run(compiler, tmp_path, source):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


def test_literals_join_in_an_arm(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split('\n') == [
        'any any any any t f',
        'a7 a7 b8 b8 c9 c9 other other',
        'low low mid mid high high high other',
        'xy xy other',
        '',
    ]


def test_bool_arm_still_needs_every_value(compiler, tmp_path):
    result = run(compiler, tmp_path, '''f = (b:bool):>string => match b {
    true | true => "t"
}
main = () => printl(f(true))
''')
    assert result.returncode != 0
    assert 'match is not exhaustive' in result.stderr, result.stderr


def test_literal_outside_the_subject_is_an_error(compiler, tmp_path):
    result = run(compiler, tmp_path, '''f = (b:bool):>string => match b {
    true | 1 => "t"
    _ => "f"
}
main = () => printl(f(true))
''')
    assert result.returncode != 0
    assert 'p.dewy:2:12: error: type mismatch: expected bool, found int' in result.stderr, result.stderr
