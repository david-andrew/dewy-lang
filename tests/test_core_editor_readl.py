"""Editor hover, signature help and completion for readl and console input/output methods."""
import pytest

from tests.test_core_editor_features import Client, compiler_path, position


def hover(client, path, text, needle, offset=0):
    result = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(text, needle, offset),
    })
    return result['contents']['value'] if result else None


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_readl_and_console_hover(client, tmp_path):
    source = tmp_path / 'readl_hover.dewy'
    text = (
        'main = () => {\n'
        '    let a = readl or_throw\n'
        '    let b = readl"name? " or_throw\n'
        '    let c = console.input("prompt? ") or_throw\n'
        '    let n = console.input_int("n? ") ?? 0\n'
        '    let x = console.input_float("x? ") ?? 0.0\n'
        '    let line = console.read_line()\n'
        '    let all = console.read_stdin() or_throw\n'
        '    console.warn(a b c n x line all)\n'
        '}\n'
    )
    source.write_text(text)
    diagnostics = client.set_text(source.as_uri(), text, 1)
    assert not [d for d in diagnostics if d['severity'] == 1], diagnostics

    h_bare = hover(client, source, text, 'readl or_throw', 2)
    assert h_bare and 'readl' in h_bare and 'line' in h_bare.lower(), h_bare

    h_prompt = hover(client, source, text, 'readl"name? "', 2)
    assert h_prompt and 'readl' in h_prompt and 'line' in h_prompt.lower(), h_prompt

    h_in = hover(client, source, text, 'console.input(', 9)
    assert h_in and 'console.input=' in h_in and 'InputFailure' in h_in, h_in

    h_int = hover(client, source, text, 'console.input_int(', 10)
    assert h_int and 'console.input_int=' in h_int and 'whole number' in h_int, h_int

    h_flt = hover(client, source, text, 'console.input_float(', 10)
    assert h_flt and 'console.input_float=' in h_flt and 'floating-point' in h_flt, h_flt

    h_rl = hover(client, source, text, 'console.read_line(', 10)
    assert h_rl and 'console.read_line=' in h_rl and 'none' in h_rl, h_rl

    h_rs = hover(client, source, text, 'console.read_stdin(', 10)
    assert h_rs and 'console.read_stdin=' in h_rs and 'FileError' in h_rs, h_rs

    h_warn = hover(client, source, text, 'console.warn(', 9)
    assert h_warn and 'console.warn=' in h_warn and 'warning' in h_warn, h_warn


def test_readl_and_console_signature_and_completion(client, tmp_path):
    source = tmp_path / 'readl_sig.dewy'
    text = (
        'main = () => {\n'
        '    let a = readl("p")\n'
        '    let b = console.input("q")\n'
        '    let c = console.\n'
        '}\n'
    )
    source.write_text(text)
    client.set_text(source.as_uri(), text, 1)

    sig_r = client.request('textDocument/signatureHelp', {
        'textDocument': {'uri': source.as_uri()},
        'position': position(text, 'readl("p")', 6),
    })
    assert sig_r and sig_r['signatures'], sig_r
    assert 'readl=' in sig_r['signatures'][0]['label'], sig_r

    sig_c = client.request('textDocument/signatureHelp', {
        'textDocument': {'uri': source.as_uri()},
        'position': position(text, 'console.input("q")', 14),
    })
    assert sig_c and sig_c['signatures'], sig_c
    assert 'console.input=' in sig_c['signatures'][0]['label'], sig_c

    comp = client.request('textDocument/completion', {
        'textDocument': {'uri': source.as_uri()},
        'position': position(text, 'console.\n', 8),
    })
    labels = {item['label'] for item in comp['items']}
    for expected in ('color', 'print', 'printl', 'info', 'warn', 'error', 'debug',
                     'input', 'input_int', 'input_float', 'read_line', 'read_stdin'):
        assert expected in labels, (expected, labels)
