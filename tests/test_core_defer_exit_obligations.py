"""facts_capture, facts_lifecycle, facts: a defer's obligations hold on every exit's path.

A return, break, continue or `or_throw` runs the defers it crosses, so their bodies are
checked on that exit's state (facts_capture: fact_run_crossed_defers, the stack in
facts.dewy), and a block left only by such exits gives them no dead visit, which would mark
their stores proven. The local interval prover (facts_lifecycle) leaves a function with a
defer to the full walk: in order, it would check the body where it is written.

Each program sets `w` unsafe just before the exit and safe on the path that falls
through, so only the exit's own check rejects it.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

HEAD = '''take = (v:uint8):>uint8 => v
R:type = [b:uint8]
g = (n:int):>int | error => if n >? 3 {error"big"} else {n}
'''
LOCALS = '''    let u:uint8 = uint8<overflow='wrap'>(n)
    let w:uint8 = 0
    let z:uint8 = 0
    let r:R = [0]
    let xs = [1 2 3]
'''
BODIES = {
    'let': ('let k:uint8 = u + w\n        printl(k)', 'fits in uint8'),
    'assign': ('z = u + w\n        printl(z)', 'fits in uint8'),
    'call': ('printl(take(u + w))', 'fits in uint8'),
    'field': ('r.b = u + w\n        printl(r.b)', 'fits in uint8'),
    'index': ('printl(xs[w])', 'xs[w]'),
}
EXITS = {
    'return_char': ('char', '    if n >? 3 {\n        w = W\n        return "e"\n    }', '    return "f"', 'printl(f(6))'),
    'return_group': ('(uint8 char)', '    if n >? 3 {\n        w = W\n        return u, "e"\n    }', '    return u, "f"',
                     '(a b) = f(6)\n    printl(a)'),
    'return_int': ('int', '    if n >? 3 {\n        w = W\n        return n\n    }', '    n + 1', 'printl(f(6))'),
    'return_void': ('void', '    if n >? 3 {\n        w = W\n        return\n    }', '    printl(n)', 'f(6)'),
    'nested_return': ('char', '    if n >? 3 {\n        if n >? 4 {\n            w = W\n            return "e"\n        }\n    }',
                      '    return "f"', 'printl(f(6))'),
    'or_throw': ('int | error', '    w = W\n    let v = g(n) or_throw', '    v', 'printl(f(6) ?? 0)'),
}
LOOP = '''f = (n:int):>void => {{
{locals}    loop i in [0..3) {{
        defer {{
            {body}
        }}
        if i >? 0 {{
            w = {bad}
            {jump}
        }}
        w = 0
    }}
}}
'''


def program(exit, body, bad):
    if exit in ('break', 'continue'):
        f = LOOP.format(locals=LOCALS, body=body.replace('\n        ', '\n            '), bad=bad, jump=exit)
        main = 'f(6)'
    else:
        rt, jump, tail, main = EXITS[exit]
        f = f'f = (n:int):>{rt} => {{\n{LOCALS}    defer {{\n        {body}\n    }}\n{jump.replace("W", str(bad))}\n    w = 0\n{tail}\n}}\n'
    return HEAD + f + f'main = () => {{\n    {main}\n}}\n'


ALL_EXITS = sorted(EXITS) + ['break', 'continue']


@pytest.mark.parametrize('body', sorted(BODIES))
@pytest.mark.parametrize('exit', ALL_EXITS)
def test_exit_checks_defer(compiler, tmp_path, exit, body):
    text, error = BODIES[body]
    rejected(compiler, tmp_path, program(exit, text, 3 if body == 'index' else 255), error)


@pytest.mark.parametrize('exit', ALL_EXITS)
def test_safe_exit_builds(compiler, tmp_path, exit):
    path = tmp_path / 'main.dewy'
    path.write_text(program(exit, BODIES['let'][0], 0))
    out = tmp_path / 'main'
    build = subprocess.run([compiler, '--internal-proof-check', 'build', path, '-o', out],
                           capture_output=True, text=True, timeout=patience(60))
    assert build.returncode == 0, build.stderr + build.stdout
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0 and 'proof violated' not in run.stdout + run.stderr, run.stderr
