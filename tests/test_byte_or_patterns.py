"""Byte literals join in an or-pattern, `b' ' | b'\\t' => ...` and `<b'a' | b'e'>`, as integers
do (compiler/dewy_reader.dewy: rd_dc_type_member, rd_dc_bare_literal, rd_dc_pattern).

A Go `case ' ', '\\t':` ports as one arm instead of one arm per byte.
"""
import subprocess

from tests.support import compiler

SOURCE = '''c = (x:uint8):>string => match x {
    b' ' | b'\\t' | b'\\n' => "ws"
    <b'a' | b'e' | 0x69> => "vowel"
    b'z' => "zed"
    _ => "other"
}
main = () => printl(c(9) c(32) c(b'a') c(b'i') c(b'z') c(b'q'))
'''


def run(compiler, tmp_path, source):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


def test_byte_or_patterns_match(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'ws ws vowel vowel zed other', result.stdout


def test_a_member_of_several_bytes_is_still_reported(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE.replace("b' ' | b'\\t'", "b' ' | b'\\txy'"))
    assert "`b'...'` is one byte, and this holds 3" in result.stderr, result.stderr


def test_an_arm_covering_a_joined_byte_again_is_unreachable(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE.replace("b'z' => \"zed\"", "b'\\t' => \"tab\""))
    assert result.returncode != 0 and 'unreachable' in result.stderr, result.stderr
