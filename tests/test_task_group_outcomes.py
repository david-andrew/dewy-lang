"""Check task_group_outcomes, task_failure_values, ownership_types, checks_type_hooks and concurrency_tasks in the editor."""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client


@pytest.mark.parametrize("case", ["owner", "copyable_owner", "nonsend", "indirect_late"])
def test_spawn_failure_hover(compiler, tmp_path, case):
    cases = Path(__file__).parent / "cases" / "taskerrors"
    client = Client(compiler, tmp_path)
    try:
        uri = (tmp_path / "main.dewy").as_uri()
        source = (cases / f"{case}.dewy").read_text()
        diagnostics = client.set_text(uri, source, 1)
        error, = [item for item in diagnostics if item["severity"] == 1]
        assert (cases / f"{case}.err").read_text().strip() in error["message"]
        assert "__task" not in error["message"]
        start = error["range"]["start"]
        assert source.splitlines()[start["line"]][start["character"]:].startswith("spawn")
        hover = client.request("textDocument/hover", {"textDocument": {"uri": uri}, "position": start})
        assert error["message"] in hover["contents"]["value"]
    finally:
        client.close()
