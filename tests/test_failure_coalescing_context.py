"""Check returned contextual errors through failure_coalescing and one_off_errors."""
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client


def test_returned_error_fallback_in_editor(compiler, tmp_path):
    cases = Path(__file__).parent / "cases" / "coalesce"
    source = (cases / "returned_contextual_error.dewy").read_text()
    client = Client(compiler, tmp_path)
    try:
        uri = (tmp_path / "main.dewy").as_uri()
        diagnostics = client.set_text(uri, source, 1)
        assert not [item for item in diagnostics if item["severity"] == 1]
        rejected = (cases / "contextual_error_outside_result.dewy").read_text()
        diagnostics = client.set_text(uri, rejected, 2)
        errors = [item for item in diagnostics if item["severity"] == 1]
        assert len(errors) == 1
        assert "type mismatch: expected int64 | Only" in errors[0]["message"]
        hover = client.request("textDocument/hover", {
            "textDocument": {"uri": uri}, "position": errors[0]["range"]["start"],
        })
        assert errors[0]["message"] in hover["contents"]["value"]
    finally:
        client.close()
