"""Top-level script error recovery strips let/mut names and avoids cascade storms."""
# Covers compiler/lsp_requests.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

GOOD = '''let entries:array<int64> = [3 1 4]
let total = 0
loop x in entries {
    total += x
}
let ranked = entries.sorted()
let top = min(2 ranked.length)
printl("{total} {top} {ranked.length}")
'''

BROKEN = '''let total = 0
loop x in entries {
    total += x
}
let ranked = entries.sorted()
let top = min(2 ranked.length)
printl("{total} {top} {ranked.length}")
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_top_level_script_recovery_suppresses_let_cascades_and_recovers(client, tmp_path):
    path = tmp_path / 'script.dewy'
    path.write_text(GOOD)
    diags = client.set_text(path.as_uri(), GOOD, 1)
    assert not [d for d in diags if d['severity'] == 1], diags

    # Deleting `let entries = ...` reports `entries` errors without cascading `ranked`/`top` errors.
    diags = client.set_text(path.as_uri(), BROKEN, 2)
    errs = [d['message'] for d in diags if d['severity'] == 1]
    assert errs and all("'entries'" in m for m in errs), errs
    assert not any("'ranked'" in m or "'top'" in m for m in errs), errs

    # Restoring the line recovers cleanly with zero errors and working hover.
    diags = client.set_text(path.as_uri(), GOOD, 3)
    assert not [d for d in diags if d['severity'] == 1], diags
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(GOOD, 'ranked', 0),
    })
    assert hover is not None and 'array<int64>' in hover['contents']['value'], hover
