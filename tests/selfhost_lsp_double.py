"""Build live compiler probes and record language-server sessions."""
import json
import os
import re
from pathlib import Path

from tests import leaf_oracle
from tests.selfhost_lower_double import cached_driver, modules_for
from tests.test_core_editor import Client

CLI_DRIVER = '''use 'main.jo'
main = ():
    lower_test_cli()
'''
DRIVER = CLI_DRIVER
_default_modules_for = modules_for


def leaf_compilers(compiler, tmp_path, leaves, recorded=True):
    """Build the live probe. Existing two-session callers receive the same compiler twice,
    with one session recording the expected outcomes."""
    live_cli = DRIVER == CLI_DRIVER and modules_for is _default_modules_for
    modules = dict(modules_for(tmp_path / 'unused.dewy', tmp_path / 'unused', () if live_cli else leaves))
    modules['driver.jo'] = DRIVER
    binary = cached_driver(compiler, tmp_path, False, modules)
    if recorded:
        return leaf_oracle.recording(binary, tmp_path, DRIVER == CLI_DRIVER), binary
    return binary, None


def source_names(texts):
    """The names a program's code uses: not its comments, nor the words inside its strings (only the
    code in their braces)."""
    names = set()
    for text in texts:
        code, quote, depth, i = [], None, 0, 0
        while i < len(text):
            c = text[i]
            if quote is None or depth:
                if quote is None and c == '#':
                    i = text.find('\n', i) if '\n' in text[i:] else len(text)
                    continue
                if quote is None and c in '"\'':
                    quote = c
                elif quote is not None and c in '{}':
                    depth += 1 if c == '{' else -1
                    code.append(' ')
                else:
                    code.append(c)
            elif c == '\\':
                i += 1
            elif c == quote:
                quote = None
            elif c == '{':
                depth = 1
                code.append(' ')
            i += 1
        names.update(re.findall(r'[A-Za-z_][A-Za-z0-9_]*', ''.join(code)))
    return sorted(names)


class Recorder(Client):
    """Every message the server sends, in order."""

    def receive(self):
        message = super().receive()
        self.log.append(message)
        return message

    def __init__(self, compiler, root):
        self.log = []
        super().__init__(compiler, root)


def session(compiler, root, steps):
    """steps: (method, params) requests, ('notify', (method, params)) notifications and ('text', (uri,
    text, version)) edits; the server's messages in order. Lowering in the server's pauses is off: whether
    a pause is long enough depends on the machine's load, and so would the diagnostics it publishes."""
    # (the names the session's documents use: its completion lists keep those, tests/leaf_oracle.py)
    texts = [path.read_text() for path in sorted(Path(root).rglob('*')) if path.suffix in ('.dewy', '.jo')]
    texts += [step[1][1] for step in steps if step[0] == 'text']
    os.environ['DEWY_LSP_NO_IDLE_LOWERING'] = '1'
    try:
        client = Recorder(compiler, root)
    finally:
        del os.environ['DEWY_LSP_NO_IDLE_LOWERING']
    try:
        for method, params in steps:
            if method == 'text':
                client.set_text(*params)
            elif method == 'notify':
                client.send(*params)
            else:
                # (an error reply is part of what the builds must agree on)
                client.serial += 1
                client.send(method, params, client.serial)
                while (message := client.receive()).get('id') != client.serial:
                    client.messages.append(message)
        client.request('shutdown', None)
    finally:
        client.process.kill()
        client.process.wait()
    transcript = json.dumps(client.log, sort_keys=True)
    if leaf_oracle.recorded(compiler):
        # (the language server's messages, its project directory named: tests/leaf_oracle.py. A
        # notification may come before or after a reply, or again, so the record holds each distinct
        # message once, sorted.)
        messages = sorted({json.dumps(m, sort_keys=True) for m in client.log})
        leaf_oracle.check_entry(lambda: {'args': ['lsp'], 'status': 0, 'names': source_names(texts),
                                         'stdout': [json.loads(leaf_oracle.without(root, m.encode())) for m in messages]})
    return transcript
