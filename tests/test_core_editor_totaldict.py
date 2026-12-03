"""The editor shows both repairs for lending a total dictionary."""
from pathlib import Path

from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401


def test_lending_totaldict_help(client, tmp_path):
    source = (Path(__file__).parent / 'cases/totaldict_mutation/lend.dewy').read_text()
    found = messages(client, tmp_path, source)
    assert any('a mutable dict parameter could remove keys' in message
               and '\nhelp: declare the mutable parameter as `@table:totaldict<' in message
               and 'or take a dict by value and pass a copy without `@`' in message
               for message in found), found
