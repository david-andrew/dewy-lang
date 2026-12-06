"""A group returned from a function written to return one value has one actionable diagnostic in the editor."""
from pathlib import Path

from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_tuple_return_help_and_no_unpack_cascades(tmp_path):
    case = Path(__file__).parent / 'cases/returned_groups/written_one.dewy'
    text = case.read_text()
    source = tmp_path / case.name
    source.write_text(text)
    client = Client(compiler_path(), tmp_path)
    try:
        published = client.set_text(source.as_uri(), text, 1)
        errors = [d for d in published if d['severity'] == 1]
        assert [d['range']['start']['line'] for d in errors] == [2], errors
        hover = hover_text(client, at(source, text, 'return n'))
        for message in (errors[0]['message'], hover):
            assert message and "'f' is written to return int" in message
            assert ':>(int string)' in message
    finally:
        client.close()
