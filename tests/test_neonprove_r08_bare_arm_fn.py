"""A bare match-arm binder shadowing a function (including prelude functions like
Path.name) warns 'shadowing the function' in both CLI and LSP (checks_match_hooks)."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_features import Client, compiler_path, position
from tests.waiting import patience

SOURCE = '''helper = (x:int):>int => x + 1
f = (s:string):>int => match s {
    "/" => 0
    abs => abs.length
}
g = (s:string):>int => match s {
    "/" => 0
    helper => helper.length
}
main = () => printl(f("abc") g("xy") helper(1))
'''


def test_bare_arm_shadowing_function_says_function(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text(SOURCE)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True,
                             timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    warnings = [line for line in checked.stderr.splitlines() if 'bare name' in line]
    assert len(warnings) == 2, checked.stderr
    assert "shadowing the function 'abs'" in warnings[0], warnings[0]
    assert "shadowing the value" not in warnings[0], warnings[0]
    assert "shadowing the function 'helper'" in warnings[1], warnings[1]


def test_bare_arm_shadowing_function_in_lsp(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        messages = [d['message'] for d in diags]
        assert any("shadowing the function 'abs'" in m for m in messages), messages
        assert any("shadowing the function 'helper'" in m for m in messages), messages
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': position(SOURCE, 'abs =>'),
        })
        assert hover is not None and 'string' in hover['contents']['value'], hover
    finally:
        client.close()
