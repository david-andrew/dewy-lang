"""lsp_text sends a library contract's related location to the source checkout."""
import shutil

import pytest

from tests.support import ROOT
from tests.test_core_editor_features import Client, compiler_path, hover_text, position
from tests.test_lsp_after_error_rounds import lowered


@pytest.mark.parametrize('cached', [True, False], ids=['checkout', 'installed'])
def test_library_contract_location(tmp_path, monkeypatch, cached):
    # Exercise both layouts independently of where this test's compiler lives.
    base = tmp_path / 'Dewy source'
    install = base / '__dewycache__/compact-core/build-123' if cached else base
    install.mkdir(parents=True)
    library = install / 'lib'
    library.symlink_to(ROOT / 'lib', target_is_directory=True)
    monkeypatch.setenv('DEWY_CORE_LIB', str(library))
    declaration = base / 'lib/prelude/text.dewy'
    if cached:
        declaration.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / 'lib/prelude/text.dewy', declaration)
    source = (ROOT / 'tests/cases/msgfix_lib_note/library_contract.dewy').read_text()
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        [error] = [d for d in lowered(client, path, source) if d['severity'] == 1]
        message = 'the contract is declared here'
        [note] = [r for r in error['relatedInformation'] if r['message'] == message]
        location = note['location']
        assert location['uri'] == declaration.as_uri()
        assert location['range']['start'] == position(declaration.read_text(), 'string<length=1>')
        hover = hover_text(client, {'textDocument': {'uri': path.as_uri()}, 'position': error['range']['start']})
        assert message in hover and '__dewycache__' not in hover
    finally:
        client.close()
