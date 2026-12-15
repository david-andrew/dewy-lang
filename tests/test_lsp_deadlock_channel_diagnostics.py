"""Deadlock and channel-graph diagnostics reach the editor as `dewy check` prints them.

The editor's checker checks what `dewy check` does (compiler/lsp_drive.dewy sets check_all), so
analyses of the whole program that start from main, as the channel graph
(compiler/deadlock_channel_graph.dewy), run there too. Each diagnostic comes with the command
line's text, severity and place, and an error's notes with places come as related information
(compiler/diagnostic_exit.dewy and compiler/error_display.dewy mark them with ide_note_at,
compiler/ide_index.dewy ide_error writes them, compiler/lsp_fixes.dewy reads them and
compiler/lsp_text.dewy publishes them)."""
import re
import subprocess

import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.waiting import patience

CLI_LINE = re.compile(r'^(.+?):(\d+):(\d+): (error|warning|note): (.*)$')


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def cli(path):
    """`dewy check`'s diagnostics: (kind, line, character, message) with 0-based places."""
    run = subprocess.run([str(compiler_path()), 'check', str(path)], capture_output=True, text=True,
                         timeout=patience(60))
    found = []
    for line in run.stderr.splitlines():
        m = CLI_LINE.match(line)
        if m:
            found.append((m.group(4), int(m.group(2)) - 1, int(m.group(3)) - 1, m.group(5)))
    return found


def publish(client, tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    return path, client.set_text(path.as_uri(), text, 1)


SEVERITY = {'error': 1, 'warning': 2}


def assert_same_as_cli(path, diags, kind, words):
    """The diagnostics `dewy check` prints with these words are published with the same text,
    severity and place; returns the published ones."""
    want = [d for d in cli(path) if d[0] == kind and words in d[3]]
    assert want, cli(path)
    got = []
    for _, line, ch, msg in want:
        same = [d for d in diags if d['message'].split('\n')[0] == msg
                and (d['range']['start']['line'], d['range']['start']['character']) == (line, ch)]
        assert same, (msg, line, ch, diags)
        assert same[0]['severity'] == SEVERITY[kind], same[0]
        got.append(same[0])
    return got


def hover_at(client, path, d):
    result = client.request('textDocument/hover', {'textDocument': {'uri': path.as_uri()},
                                                   'position': d['range']['start']})
    assert result, d
    return result['contents']['value']


CYCLE = '''ping = (out:Channel<int64> back:Channel<int64>):>void | Unsent<int64> | Closed<int64> | Canceled => {
    loop i in [0..10) { out.send(i) or_throw }
    loop i in [0..10) { back.receive or_throw; }
}
main = () => {
    let a = channel<int64>(4)
    let b = channel<int64>(4)
    concurrent {
        spawn ping(a b)
        spawn ping(b a)
    }
    printl"done"
}
'''


def test_bounded_channel_cycle_error_with_its_note(client, tmp_path):
    path, diags = publish(client, tmp_path, 'cycle.dewy', CYCLE)
    [err] = assert_same_as_cli(path, diags, 'error', 'bounded channel cycle')
    notes = [d for d in cli(path) if d[0] == 'note']
    assert notes, cli(path)
    related = err.get('relatedInformation', [])
    assert [(r['location']['range']['start']['line'], r['location']['range']['start']['character'],
             r['message']) for r in related] == [(n[1], n[2], n[3]) for n in notes], related
    assert related[0]['location']['uri'] == path.as_uri()
    assert 'bounded channel cycle' in hover_at(client, path, err)


SELF_WAIT = '''main = () => {
    let c = channel<int64>(2)
    loop i in [0..3) { c.send(i) or_throw }
    printl"{c.receive}"
}
'''


def test_channel_waiting_for_itself(client, tmp_path):
    path, diags = publish(client, tmp_path, 'self_wait.dewy', SELF_WAIT)
    [err] = assert_same_as_cli(path, diags, 'error', 'it waits for itself forever')
    assert 'waits for itself forever' in hover_at(client, path, err)


UNFILLED = '''main = () => {
    let c = channel<int64>(2)
    printl"{c.receive}"
}
'''


def test_channel_nothing_fills(client, tmp_path):
    path, diags = publish(client, tmp_path, 'unfilled.dewy', UNFILLED)
    assert_same_as_cli(path, diags, 'error', 'nothing sends into it or closes it')


UNDECIDED_CYCLE = '''ping = (out:Channel<int64> back:Channel<int64> n:int64):>void | Unsent<int64> | Closed<int64> | Canceled => {
    loop i in [0..n) { out.send(i) or_throw }
    loop i in [0..n) { back.receive or_throw; }
}
main = () => {
    let a = channel<int64>(4)
    let b = channel<int64>(4)
    let n = args().length * 10
    concurrent {
        spawn ping(a b n)
        spawn ping(b a n)
    }
    printl"done"
}
'''


def test_undecided_channel_cycle_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'undecided.dewy', UNDECIDED_CYCLE)
    [warn] = assert_same_as_cli(path, diags, 'warning', 'bounded channel cycle')
    assert 'Warning: bounded channel cycle' in hover_at(client, path, warn)


ATTEMPTS = '''ping = (out:Channel<int64> back:Channel<int64>):>void => {
    out.try_send(1);
    out.try_receive;
    out.send(2);
    out.send(3);
    back.receive;
}
main = () => {
    let a = channel<int64>(1)
    let b = channel<int64>(1)
    concurrent { spawn ping(a b); spawn ping(b a) }
}
'''


def test_queue_wait_after_attempts_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'attempts.dewy', ATTEMPTS)
    got = assert_same_as_cli(path, diags, 'warning', 'after non-waiting attempts')
    assert len(got) == 3, got


CRAWLER = '''$runtime_checks
main = () => {
    let frontier = channel<int64>(2)
    frontier.send(0) or_throw
    concurrent {
        loop _ in [0..2) {
            spawn {
                loop item in frontier or_throw {
                    if item >=? 10 {
                        frontier.close()
                        break
                    }
                    frontier.send(item + 1) or_throw
                    frontier.send(item + 2) or_throw
                    frontier.send(item + 3) or_throw
                }
            }
        }
    }
}
'''


def test_channel_may_wait_for_itself_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'crawler.dewy', CRAWLER)
    assert_same_as_cli(path, diags, 'warning', 'may wait for itself forever')


EARLY_BREAK = '''$runtime_checks
main = () => {
    let ch = channel<int64>(2)
    concurrent {
        spawn {
            loop i in [0..10) { ch.send(i) or_throw }
            ch.close()
        }
        loop true {
            let m = ch.receive
            if m is? Closed { break }
            let _ = m or_throw
            break
        }
    }
}
'''


def test_wait_after_breaking_early_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'early_break.dewy', EARLY_BREAK)
    assert_same_as_cli(path, diags, 'warning', 'after breaking early')


SAFE = '''main = () => {
    let c = channel<int64>(4)
    concurrent {
        spawn {
            loop i in [0..10) { c.send(i) or_throw }
            c.close()
        }
        loop x in c or_throw { printl"{x}" }
    }
}
'''


def test_safe_channel_program_has_no_diagnostics(client, tmp_path):
    path, diags = publish(client, tmp_path, 'safe.dewy', SAFE)
    assert not [d for d in cli(path) if d[0] != 'note'], cli(path)
    assert not diags, diags
