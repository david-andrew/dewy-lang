"""The editor presents finite dictionary coverage and key guards on the offending read."""
from pathlib import Path

import pytest

from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401


CASES = Path(__file__).parent / 'cases' / 'finite_map_diagnostics'


@pytest.mark.parametrize('case, expected', [
    ('guard', ['if name is? Setting']),
    ('missing', ["entries for 'o', 'y', 'g', 'b', 'v'", 'totaldict<Waypoint int>']),
])
def test_finite_map_diagnostic_help(client, tmp_path, case, expected):
    source = (CASES / f'{case}.dewy').read_text()
    published = messages(client, tmp_path, source, later=True)
    assert any(all(fragment in message for fragment in expected) for message in published), published
