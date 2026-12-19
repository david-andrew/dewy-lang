"""Patterns in brackets join with `|`, `<1> | <2> => ...`, as the type `<1|2>` does
(compiler/dewy_reader.dewy: rd_dc_angled_union_at, rd_dc_literal_union, rd_dc_pattern).
"""
import subprocess

from tests.support import compiler

SOURCE = '''Busy:type=[n:int]
Idle:type=[]
f = (x:int):>string => match x {
    <1> | <2> => "small"
    <3|4> | <5> => "mid"
    <-1> | <-2> => "neg"
    _ => "other"
}
g = (b:uint8):>string => match b {
    <b' '> | <b'\\t'> => "ws"
    _ => "other"
}
h = (s:string):>string => match s {
    <"a"> | <"b"> => "ab"
    _ => "other"
}
k = (v:Busy|Idle|int):>string => match v {
    <Busy> | <Idle> => "state"
    _ => "int"
}
main = () => printl(f(1) f(2) f(4) f(5) f(-2) f(9) g(9) g(32) g(b'x') h("b") h("c") k(Idle()) k(3))
'''


def run(compiler, tmp_path, source):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


def test_bracketed_patterns_join(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == 'small small mid mid neg other ws ws other ab other state int'.split(), result.stdout


def test_an_arm_covering_a_joined_member_again_is_unreachable(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE.replace('<Busy> | <Idle> => "state"\n    _ => "int"', '<Busy> | <Idle> => "state"\n    <Idle> => "idle"\n    _ => "int"'))
    assert result.returncode != 0 and 'unreachable' in result.stderr, result.stderr


def test_a_name_in_brackets_is_still_a_type(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE.replace('<1> | <2>', '<1> | <limit>'))
    assert result.returncode != 0 and "unknown type 'limit'" in result.stderr, result.stderr
