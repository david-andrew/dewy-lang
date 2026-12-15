"""Every program in examples/ goes through the editor's checker (`dewy-core lsp --dump`) without a
panic, plainly and lowered. A field positioned at its `=` (`text = ""  # ... and as text`) had its
declaration found in its comment, and the declaration's snippet panicked (compiler/ide_index.dewy
ide_name_at; examples/netpong.dewy through lib/net.jo)."""
import os
import subprocess
from pathlib import Path

import pytest

from tests.test_core_editor_features import compiler_path
from tests.waiting import patience

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted(p for p in (ROOT / 'examples').rglob('*.dewy') if '__dewycache__' not in p.parts)
ENV = dict(os.environ, DISPLAY='', WAYLAND_DISPLAY='', DEWY_NO_AUDIO='1')


def dump(path, lower):
    env = dict(ENV)
    if lower:
        env['DEWY_LOWER'] = '1'
    return subprocess.run([str(compiler_path()), 'lsp', '--dump', str(path)], capture_output=True,
                          text=True, timeout=patience(120), env=env, errors='replace')


def test_examples_are_found():
    assert ROOT / 'examples' / 'netpong.dewy' in EXAMPLES


@pytest.mark.parametrize('lower', [False, True], ids=['plain', 'lowered'])
def test_every_example_dumps_without_a_panic(lower):
    failed = []
    for path in EXAMPLES:
        r = dump(path, lower)
        if 'panic' in r.stderr or 'checker failed' in r.stderr:
            failed.append(f'{path.relative_to(ROOT)}: {r.stderr.strip()[:400]}')
    assert not failed, '\n'.join(failed)


def test_field_with_its_name_in_its_comment(tmp_path):
    (tmp_path / 'msg.jo').write_text('''struct Message:
    peer: int
    text = ""               # ... and as text: always UTF-8

make = (p: int) -> Message:
    return Message(p)
''')
    main = tmp_path / 'main.dewy'
    main.write_text('''from p"msg.jo" import (make)

main = () => {
    let m = make(1)
    printl"{m.text}"
}
''')
    r = dump(main, False)
    assert 'panic' not in r.stderr, r.stderr
    decls = [line.split('\t') for line in r.stdout.splitlines() if line.startswith('D\t')]
    assert [d[5:7] for d in decls if d[4] == 'text'] == [['text = ""', '... and as text: always UTF-8']]
