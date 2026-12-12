"""Hover on `quantile` shows both forms: one probability and an array of them."""
import pytest

from tests.test_core_editor_features import Client, at, compiler_path, hover_text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_quantile_hover_names_the_array_form(client, tmp_path):
    source = (
        'main = () => {\n'
        '    let xs:array<float64> = [3.0 1.0 2.0]\n'
        '    printl(quantile(xs [0.25 0.75]))\n'
        '}\n'
    )
    path = tmp_path / 'q.dewy'
    client.set_text(path.as_uri(), source, 1)
    text = hover_text(client, at(path, source, 'quantile(xs', 2))
    assert 'qs:array<float64>):>array<float64>' in text, text
    assert 'q:float64):>float64' in text, text
