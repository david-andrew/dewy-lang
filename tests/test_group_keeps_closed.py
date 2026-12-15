"""A group keeps its tasks' `Closed<T>`: the message and its hover name `Closed<int64>`, never
the erased `Closed<void>`."""
# Covers compiler/task_failure_values.dewy, compiler/concurrency_tasks.dewy and
# compiler/task_group_outcomes.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, hover_text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def hover_at(client, path, diag):
    start = diag['range']['start']
    return hover_text(client, {'textDocument': {'uri': path.as_uri()}, 'position': start})


CLOSED = (
    'work = (ch:Channel<int64>):>int64 | Closed<int64> | Canceled => {\n'
    '    let v = ch.receive or_throw\n'
    '    v\n'
    '}\n'
    'run = (ch:Channel<int64>):>int64 | Canceled => {\n'
    '    let group = concurrent {\n'
    '        spawn {\n'
    '            let b = work(ch) or_throw\n'
    '            printl(b)\n'
    '        }\n'
    '    }\n'
    '    group or_throw;\n'
    '    3\n'
    '}\n'
    'main = () => printl(run(channel<int64>(1)) or_throw)\n'
)


def test_group_outcome_names_the_task_closed(client, tmp_path):
    path = tmp_path / 'closed.dewy'
    diags = client.set_text(path.as_uri(), CLOSED, 1)
    errors = [d for d in diags if d.get('severity', 1) == 1]
    assert len(errors) == 1, diags
    message = errors[0]['message']
    assert 'Closed<int64>' in message and 'Closed<void>' not in message, message
    hovered = hover_at(client, path, errors[0])
    assert 'Closed<int64>' in hovered and 'Closed<void>' not in hovered, hovered
