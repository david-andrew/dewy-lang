"""The checks_cast_hooks empty-text fallback reaches diagnostics and hover."""

from tests.test_core_editor_features import Client, compiler_path


def test_empty_text_coalesce_help_in_diagnostics_and_hover(tmp_path):
    source = tmp_path / "ladder.dewy"
    text = (
        'describe = (path:array<string>):>string => path.join(" -> ") ?? "no path"\n'
        'main = () => printl(describe([]))\n'
    )
    source.write_text(text)
    uri = source.as_uri()
    expression = 'path.join(" -> ") ?? "no path"'
    help_text = '{ let text = path.join(" -> "); if text.is_empty "no path" else text }'
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(uri, text, 1)
        error = next((diag for diag in diagnostics if diag["severity"] == 1), None)
        assert error is not None, diagnostics
        assert help_text in error["message"], diagnostics
        hover = client.request("textDocument/hover", {
            "textDocument": {"uri": uri},
            "position": error["range"]["start"],
        })
        assert hover is not None
        assert help_text in hover["contents"]["value"], hover
        repaired = client.set_text(uri, text.replace(expression, help_text), 2)
        assert not [diag for diag in repaired if diag["severity"] == 1], repaired
    finally:
        client.close()
