"""A `defer` body finishes where it runs: no `return`, `or_throw`, `break` or `continue` leaves it.

decisions.md (D40 Q5) keeps `defer` for one-off actions that can't fail and don't `return`, `break`
or `or_throw`. compiler/checker_statements.dewy st_defer records the context and loop depth at the
body (compiler/checker_state.dewy defer_frames, defer_left); compiler/checker_returns.dewy
xt_return, compiler/checker_loops.dewy xb_jump and compiler/error_ops.dewy check_propagate reject a
jump that would leave it (compiler/checks_stmt_hooks.dewy defer_exit_error), pointing at the jump.
A `return` there used to overflow the stack in codegen. Loops inside the body, and functions defined
in it, keep their own jumps.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

LEAVES = '` cannot leave a `defer` body'

REJECTED = {
    'return': ('''f = (n:int):>int => {
    defer {if n >? 2 {return 5}}
    return n
}
main = () => printl(f(3))
''', 'return', '2:23'),
    'bare_return': ('''f = (n:int):>void => {
    defer {if n >? 2 {return}; printl(n)}
    printl(0)
}
main = () => f(3)
''', 'return', '2:23'),
    'fallback_return': ('''f = (s:string):>int => {
    defer {let v = int(s) ?? return 0; printl(v)}
    return 1
}
main = () => printl(f("7"))
''', 'return', '2:30'),
    'nested_block_return': ('''f = (n:int):>int => {
    loop i in [0..n) {
        defer {
            loop j in [0..2) {
                if j =? 1 {return j}
            }
        }
    }
    return n
}
main = () => printl(f(3))
''', 'return', '5:28'),
    'break': ('''main = () => {
    loop i in [0..3) {
        defer {if i =? 1 {break}}
        printl(i)
    }
}
''', 'break', '3:27'),
    'continue': ('''main = () => {
    loop i in [0..3) {
        defer {continue}
        printl(i)
    }
}
''', 'continue', '3:16'),
    'labeled_break': ('''main = () => {
    $outer loop i in [0..3) {
        loop j in [0..3) {
            defer {
                loop k in [0..2) {if k =? 1 {break $outer}}
            }
            printl(j)
        }
    }
}
''', 'break', '5:46'),
    'or_throw': ('''parse = (s:string):>int | error => if s =? "" {error"empty"} else {1}
f = (s:string):>int | error => {
    defer {let x = parse(s) or_throw; printl(x)}
    return 2
}
main = () => printl(f("a"))
''', 'or_throw', '3:20'),
}


@pytest.mark.parametrize('name', sorted(REJECTED))
def test_jump_out_of_defer_rejected(compiler, tmp_path, name):  # noqa: F811
    source, word, place = REJECTED[name]
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    text = run.stderr + run.stdout
    assert run.returncode != 0, text
    assert f'main.dewy:{place}: error: `{word}{LEAVES}' in text, text


def test_jumps_inside_defer_run(compiler, tmp_path):  # noqa: F811
    path = tmp_path / 'main.dewy'
    path.write_text('''parse = (s:string):>int | error => if s =? "" {error"empty"} else {int(s) ?? 0}
f = (n:int):>int => {
    defer {
        loop k in [0..5) {
            if k =? 2 {continue}
            if k =? 4 {break}
            printl(k)
        }
        let g = (x:int):>int => {if x >? 1 {return 1}; return 0}
        let h = (s:string):>int | error => {let v = parse(s) or_throw; v + 1}
        printl(g(n))
        printl(h("41") ?? 0)
    }
    return n
}
main = () => printl(f(3))
''')
    run = subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0, run.stderr + run.stdout
    assert run.stdout == '0\n1\n3\n1\n42\n3\n', run.stdout
