"""Top-level `x!=y` habit warning (compiler/bang_names.dewy, compiler/checker_global_initialization.dewy):
fires once at module top level in both CLI builds and LSP diagnostics, and stays quiet for spaced
`x! = y`, unbound `x`, and rebinding an existing `x!`."""
import subprocess
from tests.test_core_editor_features import Client, compiler_path


def _check_warnings(compiler, tmp_path, name, text):
    src = tmp_path / f'{name}.dewy'
    out = tmp_path / f'{name}.bin'
    src.write_text(text)
    res = subprocess.run([str(compiler), 'build', str(src), '-o', str(out)],
                         capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stdout + res.stderr
    combined = res.stdout + res.stderr
    return [line for line in combined.splitlines() if 'gives a new name' in line]


def test_top_level_bang_assign_warnings_cli(tmp_path):
    compiler = compiler_path()
    # Used in main: checked via ensure_global(in_flow=false).
    w1 = _check_warnings(compiler, tmp_path, 'used',
                         'let x = 1\nx!=2\nmain = () => { printl("{x!}") }\n')
    assert len(w1) == 1 and '`x not=? 2`' in w1[0] and '`x! = 2`' in w1[0], w1

    # Unused in main: checked via vd_decl -> ensure_global(in_flow=true); warns once, not twice.
    w2 = _check_warnings(compiler, tmp_path, 'unused',
                         'let x = 1\nx!=2\nmain = () => { printl("{x}") }\n')
    assert len(w2) == 1 and '`x not=? 2`' in w2[0], w2

    # Base `x` is a script-local array, while `x!` is a global read in main.
    w3 = _check_warnings(compiler, tmp_path, 'script_local_base',
                         'let x = [1 2]\nx!=2\nmain = () => { printl("{x!}") }\n')
    assert len(w3) == 1 and '`x not=? 2`' in w3[0], w3

    # Spaced, unbound base, and rebinding existing top-level `x!` stay quiet.
    w4 = _check_warnings(compiler, tmp_path, 'quiet',
                         'let x = 1\nx! = 2\ny!=3\nlet z = 1\nlet z! = 10\nz!=20\n'
                         'main = () => { printl("{x!} {y!} {z!}") }\n')
    assert w4 == [], w4


def test_top_level_bang_assign_warns_in_editor(tmp_path):
    source = tmp_path / 'main.dewy'
    text = 'let x = 1\nx!=2\nlet z = 1\nz! = 3\nmain = () => { printl(x! z!) }\n'
    source.write_text(text)
    client = Client(compiler_path(), tmp_path)
    try:
        published = client.set_text(source.as_uri(), text, 1)
        habit = [d for d in published if 'gives a new name' in d['message']]
        assert len(habit) == 1, published
        assert habit[0]['severity'] == 2 and habit[0]['range']['start']['line'] == 1, habit
        assert '`x not=? 2`' in habit[0]['message'] and '`x! = 2`' in habit[0]['message']
        assert not [d for d in published if d['severity'] == 1], published
    finally:
        client.close()
