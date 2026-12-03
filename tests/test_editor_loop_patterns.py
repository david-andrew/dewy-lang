"""Loop bindings use the same grammar in an unsaved editor buffer and a build."""
from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client


def test_loop_pattern_diagnostics(compiler, tmp_path):
    source = tmp_path / 'counts.dewy'
    source.write_text('let counts = ["red"->20]\n')
    client = Client(compiler, tmp_path)
    try:
        for version, pattern in enumerate(('(k v)', '{k v}'), 1):
            program = source.read_text() + f'loop {pattern} in counts printl"{{k}} {{v}}"\n'
            diagnostics = client.set_text(source.as_uri(), program, version)
            assert not [d for d in diagnostics if d['severity'] == 1], diagnostics
    finally:
        client.close()
