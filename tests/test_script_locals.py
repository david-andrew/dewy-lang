"""The entry file's top-level bindings that only its statements use are locals of its implicit main
(compiler/script_locals.dewy): they prove as they would inside `main`, and everything else stays global."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def run(compiler, tmp_path, text, name='script'):
    source = tmp_path / f'{name}.dewy'
    source.write_text(text)
    return subprocess.run([compiler, 'run', source], capture_output=True, text=True, timeout=patience(120))


@pytest.mark.core_quick
def test_script_locals_prove_like_main(compiler, tmp_path):
    ran = run(compiler, tmp_path, '''let left:array<int> = []
let right:array<int> = []
loop k in [0..3) {
    left.push(k)
    right.push(k * 2)
}
printl(right[left.length - 1])
''')
    assert ran.returncode == 0 and ran.stdout == '4\n', ran.stdout + ran.stderr


def test_script_locals_keep_what_functions_name(compiler, tmp_path):
    # `total` is named by a function: it stays a global the function changes.
    ran = run(compiler, tmp_path, '''let total = 0
add = (n:int) => total += n
let seen:array<int> = []
loop n in [1 2 3] {
    add(n)
    seen.push(n)
}
printl("{total} {seen[seen.length - 1]}")
''')
    assert ran.returncode == 0 and ran.stdout == '6 3\n', ran.stdout + ran.stderr


def test_script_locals_keep_order_checks(compiler, tmp_path):
    # A handle kept in one of main's locals still reaches the global read before its value.
    ran = run(compiler, tmp_path, '''f=():>int => b + 1
let saved=@f
let a=saved()
let b=41
printl(a)
''')
    assert ran.returncode != 0 and "'b' is used before it has its value" in ran.stderr, ran.stderr


def test_script_locals_reassignment_stays_one_binding(compiler, tmp_path):
    ran = run(compiler, tmp_path, '''let x = 5
x = 6
let y:int = 1
y += x
printl("{x} {y}")
''')
    assert ran.returncode == 0 and ran.stdout == '6 7\n', ran.stdout + ran.stderr
