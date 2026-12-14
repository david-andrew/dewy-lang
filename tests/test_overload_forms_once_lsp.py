"""Versions of a function that read the same are named once in the no-version message and its hover."""
# Covers compiler/checks_read_code.dewy.
import pytest

from tests.test_core_editor_features import Client, at, compiler_path, hover_text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_fmt_forms_named_once_in_hover(client, tmp_path):
    source = (
        'main = () => {\n'
        '    let h = 7\n'
        '    printl(fmt(h "02"))\n'
        '}\n'
    )
    path = tmp_path / 'fmt.dewy'
    diags = client.set_text(path.as_uri(), source, 1)
    errors = [d for d in diags if d.get('severity', 1) == 1]
    assert len(errors) == 1, diags
    assert 'its only form is fmt(pattern:string)' in errors[0]['message'], errors
    assert errors[0]['message'].count('fmt(pattern:string)') == 1, errors
    hovered = hover_text(client, at(path, source, 'fmt(h', 1))
    assert 'its only form is fmt(pattern:string)' in hovered, hovered
