"""A dictionary's mutable argument mismatch from checks_call_errors appears in hover."""

from tests.support import ROOT
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_dictionary_borrow_preserves_value_type(tmp_path):
    source = (ROOT / 'tests/cases/dictionary_value_widening/borrow.dewy').read_text()
    path = tmp_path / 'borrow.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        expected = "the function could store a value its parameter allows and this dictionary's values do not"
        diags = client.set_text(path.as_uri(), source, 1)
        assert any(expected in d['message'] for d in diags), diags
        hovered = hover_text(client, at(path, source, 'write(@d)'))
        assert hovered and expected in hovered, hovered
    finally:
        client.close()
