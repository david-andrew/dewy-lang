"""The values a generic block declares are kept by their declaration (value_binders.dewy): each
function's own, so two functions declaring the same name each get theirs, a lambda's too."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def run(compiler, source):  # noqa: F811
    return subprocess.run([compiler, 'run', source], capture_output=True, text=True, timeout=patience(60), check=False)


def test_each_declaration_keeps_its_values(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(
        'n = 7\n'
        'count = <n:int>(row:array<int length=[n]>):>int => n\n'
        'square = <n:int>(big:bool):>array<int length=[n n]> => {\n'
        '    if big {return ones<int>(3 3)}\n'
        '    return ones<int>(1 1)\n'
        '}\n'
        'plain = (row:array<int length=[m]>):>int => m\n'
        'printl(count([1 2]) square(true).length plain([4 5 6]) n)\n')
    ran = run(compiler, source)
    assert ran.returncode == 0 and ran.stdout == '2 [3 3] 3 7\n', ran.stderr


def test_a_value_the_result_names_is_owed_by_each_return(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text('square = <n:int>():>array<int length=[n n]> => ones<int>(2 3)\nprintl(square().length)\n')
    ran = run(compiler, source)
    assert ran.returncode != 0 and 'violates the declared contract' in ran.stderr, ran.stderr
