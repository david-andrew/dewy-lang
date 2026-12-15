"""`$breakpoint` in a program run with `dewy file.dewy` opens the prompt of `dewy` on the paused
frame: its parameters, locals and captures are names there, any input the prompt takes works, and
assigning changes the program. `\\c` continues, `\\q` quits (status 130). A built program, which
has no compiler beside it, keeps its old prompt."""
import os
import platform
import subprocess

import pytest

from tests.repl_pty import run_repl
from tests.support import compiler  # noqa: F401
from tests.waiting import patience

pytestmark = pytest.mark.skipif(platform.system() != 'Linux', reason='the prompt hosts programs on Linux')

SOURCE = '''Point:type = [x:int y:int]
scale = (p:Point k:int):>Point => {
    let q = Point[p.x*k p.y*k]
    let names = ["a" "b"]
    let counter = 0
    let bump = ($capture @counter) => {counter += 1}
    bump()
    $breakpoint
    printl"scaled {q} {names} {counter}"
    q
}
main = () => {
    loop i in 1..2 {
        let r = scale(Point[i 2] 3)
        printl"r={r}"
    }
    exit(7)
}
'''


def run(compiler, tmp_path, text, source=SOURCE, name='program.dewy', timeout=120):  # noqa: F811
    (tmp_path / name).write_text(source)
    env = {**os.environ, 'TMPDIR': str(tmp_path), 'DEWY_REPL_HISTORY': ''}
    return subprocess.run([compiler, name], cwd=tmp_path, input=text, capture_output=True, text=True,
                          timeout=patience(timeout), check=False, env=env)


def test_names_of_the_frame_and_the_program_evaluate(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'q\np.x + k\nnames\ncounter\nscale(Point[1 1] 2)\n\\c\n\\c\n')
    assert ran.returncode == 7, ran.stdout + ran.stderr
    lines = ran.stdout.splitlines()
    assert lines[:4] == ['[x=3 y=6]', '4', '["a" "b"]', '1'], ran.stdout
    # (scale's own breakpoint does not stop inside the input that calls it)
    assert lines[4:6] == ['scaled [x=2 y=2] ["a" "b"] 1', '[x=2 y=2]'], ran.stdout
    assert 'r=[x=3 y=6]' in lines and 'r=[x=6 y=6]' in lines
    assert '── breakpoint at program.dewy:8 ──' in ran.stderr and '  counter = 1' in ran.stderr


def test_assigning_changes_the_program(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'q.x = 100\nnames.push("c")\ncounter = 40\nq\n\\c\n\\c\n')
    lines = ran.stdout.splitlines()
    assert lines[0] == '[x=100 y=6]' and 'scaled [x=100 y=6] ["a" "b" "c"] 40' in lines, ran.stdout + ran.stderr
    assert 'r=[x=100 y=6]' in lines


def test_a_local_function_runs_and_changes_its_captured_names(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'bump()\ncounter\n\\c\n\\c\n')
    assert ran.stdout.splitlines()[0] == '2', ran.stdout + ran.stderr
    assert 'scaled [x=3 y=6] ["a" "b"] 2' in ran.stdout


def test_declarations_stay_for_later_breakpoints(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'let z = q.x + 1\ntwice = (v:int) => 2v\n\\c\ntwice(z)\nz\n\\c\n')
    lines = ran.stdout.splitlines()
    assert lines[-2:] == ['8', '4'] or ['8', '4'] == [x for x in lines if x in ('8', '4')], ran.stdout + ran.stderr


def test_quit_ends_the_program_with_130(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'k\n\\q\n')
    assert ran.returncode == 130 and ran.stdout.splitlines() == ['3'], ran.stdout + ran.stderr


def test_a_failing_input_leaves_the_program_as_it_was(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'nope\nnames[5]\nq.x = 99\npanic("boom")\nq\n\\c\n\\c\n')
    assert ran.returncode == 7, ran.stdout + ran.stderr
    assert "unknown name 'nope'" in ran.stderr and 'boom' in ran.stderr
    assert ran.stdout.splitlines()[0] == '[x=3 y=6]' or '[x=99 y=6]' in ran.stdout, ran.stdout
    # the input that panicked was not kept: the earlier assignment was
    assert 'scaled [x=99 y=6]' in ran.stdout


def test_end_of_input_continues_the_program(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, '')
    assert ran.returncode == 7 and 'r=[x=3 y=6]' in ran.stdout and 'r=[x=6 y=6]' in ran.stdout


def test_exit_in_an_input_ends_the_program_with_its_status(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'exit(9)\n')
    assert ran.returncode == 9 and 'scaled' not in ran.stdout, ran.stdout + ran.stderr


def test_top_level_breakpoint_and_statements(compiler, tmp_path):  # noqa: F811
    source = 'let total = 5\nfor_show = (xs:array<int>) => {\n    let n = xs.length\n    $breakpoint\n    printl"n={n}"\n}\nfor_show([1 2 3])\n'
    ran = run(compiler, tmp_path, 'n * 2\nxs\ntotal\n\\c\n', source)
    assert ran.returncode == 0 and ran.stdout.splitlines() == ['6', '[1 2 3]', '5', 'n=3'], ran.stdout + ran.stderr


def test_a_pty_prompt(compiler, tmp_path):  # noqa: F811
    (tmp_path / 'program.dewy').write_text(SOURCE)
    ran = run_repl(compiler, 'q\n\\c\n\\c\n', tmp_path, {'TMPDIR': str(tmp_path)}, args=['program.dewy'])
    assert ran.returncode == 7 and '[x=3 y=6]' in ran.stdout and 'r=[x=6 y=6]' in ran.stdout, ran.stdout + ran.stderr


def test_a_built_program_keeps_its_own_prompt(compiler, tmp_path):  # noqa: F811
    (tmp_path / 'program.dewy').write_text(SOURCE)
    built = subprocess.run([compiler, 'build', 'program.dewy', '-o', 'program'], cwd=tmp_path,
                           capture_output=True, text=True, timeout=patience(120), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(tmp_path / 'program')], cwd=tmp_path, input='q\n\\h\n\\c\n\\c\n',
                         capture_output=True, text=True, timeout=patience(60), check=False)
    assert ran.returncode == 7 and 'cannot evaluate an expression' in ran.stderr, ran.stdout + ran.stderr
    assert ran.stdout.splitlines()[0] == 'scaled [x=3 y=6] ["a" "b"] 1'
