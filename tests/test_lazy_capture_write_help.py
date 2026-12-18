"""A `lazy` body advancing a generator it captured is told to bind it in the body first
(compiler/expr_error_context.dewy). A `lazy` body takes its captures as they are when it is
made and has no capture list, so the closure help's `$capture` cannot apply to it; the body's
own `let a2 = a` (a move, for a generator) is its changing state, and that repair runs."""
import subprocess

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''pull = (@g:generator<int>):>int? => {{
    loop x in g {{ return x }}
    none
}}
evens = (n:int):>generator<int> => lazy loop i in 0..n {{ i * 2 }}
odds = (n:int):>generator<int> => lazy loop i in 0..n {{ i * 2 + 1 }}
merge2 = (a:generator<int> b:generator<int>):>generator<int> => lazy {{
{bind}    let x = pull(@{a})
    let y = pull(@{b})
    loop x isnt? none or y isnt? none {{
        if y is? none or (x isnt? none and x <=? y) {{
            x ?? 0
            x = pull(@{a})
        }}
        else {{
            y ?? 0
            y = pull(@{b})
        }}
    }}
}}
main = ():>void => {{
    printl([merge2(evens(4) odds(3))...])
}}
'''
BAD = SOURCE.format(bind='', a='a', b='b')
HELP = 'bind it inside the `lazy` body first, `let a2 = a`, and use `a2` there'


def test_lazy_capture_write_names_the_binding(compiler, tmp_path):
    path = tmp_path / 'm.dewy'
    path.write_text(BAD)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert "error: this `lazy` body changes 'a', which it takes as it is when the generator is made" in result.stderr, result.stderr
    assert HELP in result.stderr and '$capture' not in result.stderr, result.stderr
    path.write_text(SOURCE.format(bind='    let a2 = a\n    let b2 = b\n', a='a2', b='b2'))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '[0 1 2 3 4 5 6 7 8]\n', ran.stdout + ran.stderr


def test_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = messages(client, tmp_path, BAD, name='m.dewy')
        assert any(HELP in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'm.dewy').as_uri()},
            'position': position(BAD, '@a)', 1),
        })
        assert res is not None and HELP in res['contents']['value'], res
    finally:
        client.close()
