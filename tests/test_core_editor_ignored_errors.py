"""A bare call that may fail reaches the editor as a warning naming the failure kinds and the
ways to take it; under `$no_implicitly_ignored_errors` (D57 Q4) it is an error with that help."""
from tests.test_core_editor_features import Client, compiler_path
import pytest

PROGRAM = '''Oops:type=type of error
risky=(n:int64):>void|Oops=>{
    if n >? 2 return Oops
}
main=()=>{
    risky(4)
    risky(1);
    printl"end"
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def published(client, tmp_path, text):
    path = tmp_path / 'main.dewy'
    path.write_text(text)
    return [d for d in client.set_text(path.as_uri(), text, 1) if 'gives nothing when it succeeds' in d['message']]


def test_bare_failing_call_is_a_warning(client, tmp_path):
    found = published(client, tmp_path, PROGRAM)
    assert len(found) == 1, found
    assert found[0]['severity'] == 2 and found[0]['range']['start'] == {'line': 5, 'character': 4}, found
    message = found[0]['message']
    assert 'Oops when it fails, and the failure is dropped here' in message, message
    assert '`or_throw`' in message and '`??`' in message and '`f();`' in message, message


def test_tag_makes_it_an_error_with_its_help(client, tmp_path):
    found = published(client, tmp_path, '$no_implicitly_ignored_errors\n' + PROGRAM)
    assert len(found) == 1, found
    assert found[0]['severity'] == 1 and found[0]['range']['start'] == {'line': 6, 'character': 4}, found
    message = found[0]['message']
    assert '`$no_implicitly_ignored_errors` asks that no failure be dropped unseen' in message, message
    assert 'propagate it with `or_throw`, handle it with `??`, or discard it on purpose with `f();`' in message, message
