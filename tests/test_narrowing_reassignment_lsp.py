"""A replacement narrowed by checker_narrow_writes is visible in hover."""

from tests.support import ROOT
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_new_union_member_in_hover(tmp_path):
    source = (ROOT / 'tests/cases/narrowing_reassignment/change_arm.dewy').read_text()
    path = tmp_path / 'change_arm.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        assert not [d for d in diags if d['severity'] == 1], diags
        hovered = hover_text(client, at(path, source, 'u + 1'))
        assert hovered and 'u: int64' in hovered, hovered
    finally:
        client.close()
