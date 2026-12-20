"""Joined arms in a match the shaped checks take (one with a refined arm, compiler/checks_shaped.dewy
shape_joined_arm): `<string> | <7>`, `<string | 7>`, `1 | 2` and `"a" | "b"` test each of their
patterns, any one matching, and cover what each covers. A string literal over a union holding
`string` tests that member and then its value (shape_string_member).
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401

NEG = 'small:int64<small <? 0> => "neg"'


def run(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True, cwd=tmp_path)


def matcher(*arms):
    body = ''.join(f'    {arm}\n' for arm in arms)
    return f'f = (v:string | int64):>string => match v {{\n{body}}}\n'


@pytest.mark.parametrize('arm', ['<string> | <7> => "s7"', '<string | 7> => "s7"', '<string> | 7 => "s7"'])
def test_type_and_literal_arm_beside_a_refined_arm(compiler, tmp_path, arm):
    source = matcher(arm, NEG, 'n:int64 => "n {n}"') + 'printl("{f("x")} {f(7)} {f(-3)} {f(9)}")\n'
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 's7 s7 neg n 9\n'


def test_literal_joins_beside_a_refined_arm(compiler, tmp_path):
    source = (matcher('1 | 2 => "12"', '"a" | "b" => "ab"', NEG, '<string> => "str"', '_ => "other"')
              + 'printl("{f(1)} {f(2)} {f("a")} {f("b")} {f("c")} {f(-1)} {f(5)}")\n')
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == '12 12 ab ab str neg other\n'


def test_a_string_literal_arm_beside_a_refined_arm(compiler, tmp_path):
    source = matcher('"a" => "a"', NEG, '<string> => "str"', 'n:int64 => "n"') + 'printl("{f("a")} {f("z")} {f(-1)} {f(4)}")\n'
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'a str neg n\n'


def test_a_literal_covers_only_its_value(compiler, tmp_path):
    result = run(compiler, tmp_path, matcher('<string> | <7> => "s7"', NEG) + 'printl(f(1))\n')
    assert result.returncode != 0
    assert 'this match has no arm for int64 values from 0' in result.stderr, result.stderr


def test_a_joined_arm_covering_every_member_leaves_later_arms_unreachable(compiler, tmp_path):
    result = run(compiler, tmp_path, matcher('<string> | <int64> => "all"', NEG) + 'printl(f(1))\n')
    assert result.returncode != 0
    assert 'main.dewy:3:5: error: this arm is unreachable' in result.stderr, result.stderr


def test_a_joined_arm_after_a_refined_arm_takes_the_rest(compiler, tmp_path):
    source = matcher(NEG, '<string> | <int64> => "all"') + 'printl("{f(-1)} {f(1)} {f("x")}")\n'
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 'neg all all\n'


def test_bare_name_beside_a_refined_arm_says_to_bracket_it(compiler, tmp_path):
    result = run(compiler, tmp_path, matcher(NEG, 'string | 7 => "s"', 'n:int64 => "n"') + 'printl(f(1))\n')
    assert result.returncode != 0
    assert '`string` here would be a name, not the type: write `<string> | 7`' in result.stderr, result.stderr
