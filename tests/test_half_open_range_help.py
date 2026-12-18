"""`start..<stop` names Dewy's half-open range, `[start..stop)` (compiler/dewy_reader.dewy),
wherever the statement stops reading, and the named repair runs."""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

PRELUDE = 'main = () => {\n    let start = 1\n    let stop = 4\n    let xs = [1 2 3]\n'


@pytest.mark.parametrize('line, written, repair, out', [
    ('loop i in start..<stop {printl(i)}', 'start..<stop', '[start..stop)', '1\n2\n3\n'),
    ('let r = start..<stop\n    printl(r)', 'start..<stop', '[start..stop)', '[1..3]\n'),
    ('printl(xs[0..<2])', '0..<2', '[0..2)', '[1 2]\n'),
])
def test_half_open_range_names_the_form(compiler, tmp_path, line, written, repair, out):
    path = tmp_path / 'r.dewy'
    path.write_text(PRELUDE + f'    {line}\n}}\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert f'error: `..<` is not a range here: a range that stops before its end is `{repair}`' in result.stderr, result.stderr
    path.write_text(PRELUDE + f'    {line.replace(written, repair)}\n}}\n')
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == out, ran.stdout + ran.stderr


def test_half_open_range_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = PRELUDE + '    loop i in start..<stop {printl(i)}\n}\n'
        found = messages(client, tmp_path, source, name='r.dewy')
        assert any('`[start..stop)`' in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'r.dewy').as_uri()},
            'position': position(source, '..<', 0),
        })
        assert res is not None and '`[start..stop)`' in res['contents']['value'], res
    finally:
        client.close()
