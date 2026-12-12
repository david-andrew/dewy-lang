"""Exercise failure selection in dewy_reader, failure_coalescing and error_ops."""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client

CASES = Path(__file__).parent / "cases" / "failure_complement"


@pytest.mark.parametrize(
    ("case", "text", "severity"),
    [
        ("excluded_kind_absent", "excludes Canceled", 2),
        ("fallback_unreachable", "fallback is unreachable", 1),
        ("nonoptional", "needs an optional on the left", 1),
        ("receive_retry", "`??<~Canceled> continue`", 2),
    ],
)
def test_failure_complement_diagnostics_in_hover(compiler, tmp_path, case, text, severity):
    source = tmp_path / "main.dewy"
    source.write_text("main = () => printl(0)\n")
    client = Client(compiler, tmp_path)
    try:
        uri = source.as_uri()
        diagnostics = client.set_text(uri, (CASES / f"{case}.dewy").read_text(), 1)
        matches = [d for d in diagnostics if text in d["message"] and d["severity"] == severity]
        assert len(matches) == 1, diagnostics
        hover = client.request("textDocument/hover", {
            "textDocument": {"uri": uri}, "position": matches[0]["range"]["start"],
        })
        assert hover and text in hover["contents"]["value"], hover
    finally:
        client.close()
