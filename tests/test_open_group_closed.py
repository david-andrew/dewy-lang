"""concurrency_tasks and task_failure_values keep an indirect writer's Closed<T>."""
from tests.support import ROOT
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_open_group_closed_patterns_in_editor(tmp_path):
    source = (ROOT / 'tests/cases/open_group_closed/instances.dewy').read_text()
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        assert not [d for d in diags if d['severity'] == 1], diags
        for name, kind in [('n', 'int64'), ('s', 'string')]:
            pattern = f'Closed<{kind}>'
            hover = hover_text(client, at(path, source, f'{name}:{pattern} =>'))
            assert pattern in hover, hover
    finally:
        client.close()
