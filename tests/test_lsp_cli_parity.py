"""The editor says what `dewy check` says, where they once differed:

- a library's functions are checked as a compile checks them, those called (or all of a library
  file being edited), not all of them: physics3d's `triangles` reads the game prelude's ModelData,
  there only in a game (compiler/checker_program.dewy);
- the versions a call could have meant are listed in the order they are declared, whichever the
  editor loaded first, and never those taking the library's own types (compiler/checks_read_code.dewy);
- a proof's notes name the loop that changed a value, as the command line's do: the editor
  summarizes loops too (compiler/facts_loops.dewy)."""
import re
import subprocess

import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_after_error_rounds import from_cli, lowered, shown
from tests.test_lsp_deadlock_channel_diagnostics import CLI_LINE, publish
from tests.waiting import patience


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def notes(path):
    """`dewy check`'s placed notes: (line, character, text), 0-based."""
    run = subprocess.run([str(compiler_path()), 'check', str(path)], capture_output=True, text=True,
                         timeout=patience(60))
    out = []
    for line in run.stderr.splitlines():
        m = CLI_LINE.match(line)
        if m and m.group(4) == 'note':
            out.append((int(m.group(2)) - 1, int(m.group(3)) - 1, m.group(5)))
    return out


@pytest.mark.parametrize('text', [
    'import physics3d\nlet world=physics3d.World[]\nlet body=world.add_box(vec3(0 0 0) vec3(1 1 1))\n'
    'world.remove(body)\nprintl(world.kind(body))\n',
    'import physics\nmain=()=>{\n    let w=physics.World[]\n    let b=w.add_polygon(vec2(0 0) [vec2(0 0) vec2(1 1)])\n'
    '    printl(w.bodies.items.length)\n}\n',
], ids=['physics3d', 'physics'])
def test_a_library_is_checked_as_a_compile_checks_it(client, tmp_path, text):
    path = tmp_path / 'uses_physics.dewy'
    path.write_text(text)
    diags = lowered(client, path, text)
    want = from_cli(path)
    assert want, want
    assert shown(diags) == want
    assert not [d for d in diags if 'unknown' in d['message']], diags


def test_the_versions_a_call_could_have_meant(client, tmp_path):
    text = 'Thing:type=[a:int64]\nmain=()=>{\n    let t=Thing[1]\n    printl(sum(t))\n}\n'
    path, diags = publish(client, tmp_path, 'overloads.dewy', text)
    want = from_cli(path)
    assert [d for d in want if 'there are' in d[3]], want
    assert shown(diags) == want
    assert not re.search(r'\(\w+:__', diags[0]['message']), diags


def test_a_proofs_notes_name_the_loop(client, tmp_path):
    text = 'main = () => {\n    let xs = [3 1 2]\n    loop xs.length >? 0 { xs.pop(); }\n    printl(xs[0])\n}\n'
    path = tmp_path / 'shrink.dewy'
    path.write_text(text)
    want = notes(path)
    assert ('after this loop' in want[0][2]), want
    diags = lowered(client, path, text)
    (error,) = [d for d in diags if d['severity'] == 1]
    got = [(r['location']['range']['start']['line'], r['location']['range']['start']['character'], r['message'])
           for r in error.get('relatedInformation', [])]
    assert got == want
