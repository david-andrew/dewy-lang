"""Annotated return flowing back to an only-returned local and growable-row LSP hint."""
# Covers compiler/integer_list_inference.dewy, compiler/checker_vardecls.dewy,
# and compiler/coerce_expression.dewy.
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_return_local_flow_hover_and_growable_hint(client, tmp_path):
    ok_source = (
        'Vec3:type = array<int length=3>\n'
        'shift = (pts:array<Vec3> dx:int):>array<Vec3> => {\n'
        '    placed = [loop p in pts [p[0] + dx p[1] p[2]]]\n'
        '    return placed\n'
        '}\n'
        'main = () => {\n'
        '    pts:array<Vec3> = [[1 2 3] [4 5 6]]\n'
        '    printl(shift(pts 10).length)\n'
        '}\n'
    )
    path = tmp_path / 'ok.dewy'
    path.write_text(ok_source)
    diags = client.set_text(path.as_uri(), ok_source, 1)
    assert not [d for d in diags if d['severity'] == 1], diags
    h_placed = hover_text(client, at(path, ok_source, 'return placed', 7))
    assert 'array<array<int length=3>>' in h_placed, h_placed

    bad_source = (
        'Vec3:type = array<int length=3>\n'
        'shift = (pts:array<Vec3> dx:int):>array<Vec3> => {\n'
        '    placed = [loop p in pts [p[0] + dx p[1] p[2]]]\n'
        '    if placed.length >? 0 { placed[0].push(99) }\n'
        '    return placed\n'
        '}\n'
        'main = () => {\n'
        '    pts:array<Vec3> = [[1 2 3]]\n'
        '    printl(shift(pts 10).length)\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_source, name='bad.dewy')
    text = '\n'.join(found)
    assert 'growable rows cannot become fixed-length rows' in text, found
    assert 'annotate `placed:array<array<int length=3>> = ...`' in text, found
    assert 'or return the comprehension directly' in text, found
