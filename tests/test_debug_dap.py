"""Debugging a Dewy program from an editor works with no setup: a breakpoint in a .dewy file stops
there with its locals, steps, continues, and a panic stops in the program's own frames. The Debug
Adapter Protocol is driven headlessly, as VS Code does, against the adapters installed here: gdb's
built-in one, and CodeLLDB (the engine of editors/vscode) when found in DEWY_CODELLDB or in
~/.vscode/extensions."""
import glob
import os
import platform
import random
import shutil
import subprocess

import pytest

from tests.dap_client import Dap, DapError, socket_adapter, stdio_adapter  # noqa: F401
from tests.support import compiler  # noqa: F401

SOURCE = '''pick = (n:int):>int => {
    let base = 100
    if n >? 1 {
        n * base
    } else {
        n
    }
}
main = () => {
    let name = "dewy"
    let xs = [1 2 3]
    let total = pick(2) + pick(1)
    printl"{name} {xs} {total}"
}
'''

PANICKING = '''risky = (limit:int):>int => {
    let base = 10
    if limit >=? 0 { panic("boom {limit}") }
    base
}
main = () => {
    let n = 7
    printl"{risky(n)}"
}
'''


def codelldb():
    found = os.environ.get('DEWY_CODELLDB') or next(iter(sorted(glob.glob(os.path.expanduser(
        '~/.vscode*/extensions/vadimcn.vscode-lldb-*/adapter/codelldb')))), None)
    return found if found and os.access(found, os.X_OK) else None


def gdb_has_dap():
    if not shutil.which('gdb'):
        return False
    probe = subprocess.run(['gdb', '-nx', '-batch', '-ex', 'python import gdb.dap'],
                           capture_output=True, text=True, timeout=30, check=False)
    return probe.returncode == 0


def build(compiler, tmp_path, text):  # noqa: F811
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        pytest.skip('native Linux x86-64 required')
    source = tmp_path / 'program.dewy'
    source.write_text(text)
    binary = tmp_path / 'program'
    # (as the editor extension builds it: variable information, a debug build)
    built = subprocess.run([compiler, 'build', str(source), '-g', '-o', str(binary)],
                           capture_output=True, text=True, timeout=120, check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    return source, binary


class Session:
    """One debug session on a program, over either adapter, with the editor's settings."""

    def __init__(self, kind, compiler, source, binary, stop_on_panic=False):  # noqa: F811
        self.kind, self.source, self.binary = kind, str(source), str(binary)
        self.printers = compiler.parent.parent / 'lib/debug'
        self.stop_on_panic = stop_on_panic

    def __enter__(self):
        if self.kind == 'gdb':
            self.process, self.dap = stdio_adapter(['gdb', '-nx', '-q', '-iex', f'source {self.printers}/dewy_gdb.py', '-i', 'dap'])
            self.dap.request('initialize', {'adapterID': 'gdb', 'linesStartAt1': True, 'columnsStartAt1': True})
            self.dap.send('launch', {'program': self.binary, 'cwd': os.path.dirname(self.source)})
        else:
            adapter = codelldb()
            port = random.randint(30000, 60000)
            self.process, self.dap = socket_adapter(
                [adapter, '--port', str(port), '--liblldb', os.path.join(os.path.dirname(os.path.dirname(adapter)), 'lldb/lib/liblldb.so')], port)
            self.dap.request('initialize', {'clientID': 'dewy-test', 'adapterID': 'lldb', 'linesStartAt1': True, 'columnsStartAt1': True, 'pathFormat': 'path'})
            # (the configuration editors/vscode/core-debug.js hands CodeLLDB)
            commands = [f'command script import "{self.printers}/dewy_lldb.py"']
            if self.stop_on_panic:
                commands.append('breakpoint set -n __panic')
            self.dap.send('launch', {'type': 'lldb', 'request': 'launch', 'name': 'dewy', 'program': self.binary, 'args': [],
                                      'cwd': os.path.dirname(self.source), 'initCommands': commands})
        self.dap.event('initialized')
        return self

    def start(self, lines):
        breakpoints = self.dap.request('setBreakpoints', {'source': {'path': self.source}, 'breakpoints': [{'line': n} for n in lines]})
        if self.stop_on_panic and self.kind == 'gdb':
            self.dap.request('setFunctionBreakpoints', {'breakpoints': [{'name': '__panic'}]})
        elif self.kind == 'lldb':
            self.dap.request('setExceptionBreakpoints', {'filters': []})
        self.dap.request('configurationDone')
        return breakpoints

    def stop(self):
        self.thread = self.dap.event('stopped')['threadId']
        frames = self.dap.request('stackTrace', {'threadId': self.thread})['stackFrames']
        return [(f['name'], (f.get('source') or {}).get('path'), f['line'], f['id']) for f in frames]

    def variables(self, frame):
        values = {}
        for scope in self.dap.request('scopes', {'frameId': frame})['scopes']:
            if scope['name'] in ('Registers', 'Global', 'Static'):
                continue
            for v in self.dap.request('variables', {'variablesReference': scope['variablesReference']})['variables']:
                values[v['name']] = v['value']
        return values

    def __exit__(self, *failure):
        try:
            self.dap.request('disconnect', {}, timeout=10)
        except DapError:
            pass
        self.process.kill()
        self.process.wait()


KINDS = [pytest.param('gdb', id='gdb'), pytest.param('lldb', id='codelldb')]


def need(kind):
    if kind == 'gdb' and not gdb_has_dap():
        pytest.skip("gdb with its Debug Adapter Protocol server required")
    if kind == 'lldb' and not codelldb():
        pytest.skip('CodeLLDB required (set DEWY_CODELLDB to its adapter/codelldb)')


@pytest.mark.parametrize('kind', KINDS)
def test_breakpoint_stops_with_locals_and_continues(compiler, tmp_path, kind):  # noqa: F811
    need(kind)
    source, binary = build(compiler, tmp_path, SOURCE)
    with Session(kind, compiler, source, binary) as session:
        # line 4 is the value of the `if` branch; 13 the last line of `main`
        session.start([4, 13])
        frames = session.stop()
        name, path, line, frame = frames[0]
        assert (name, path, line) == ('pick', str(source), 4), frames
        assert session.variables(frame)['n'] == '2' and session.variables(frame)['base'] == '100'
        assert frames[1][:3] == ('main', str(source), 12), frames
        session.dap.request('continue', {'threadId': session.thread})
        frames = session.stop()
        name, path, line, frame = frames[0]
        assert (name, path, line) == ('main', str(source), 13), frames
        values = session.variables(frame)
        assert values['name'] == '"dewy"' and values['xs'] == '[1 2 3]' and values['total'] in ('201', '201'), values
        session.dap.request('continue', {'threadId': session.thread})
        session.dap.event('terminated')


@pytest.mark.parametrize('kind', KINDS)
def test_step_over_reaches_the_next_line(compiler, tmp_path, kind):  # noqa: F811
    need(kind)
    source, binary = build(compiler, tmp_path, SOURCE)
    with Session(kind, compiler, source, binary) as session:
        session.start([10])
        assert session.stop()[0][2] == 10
        session.dap.request('next', {'threadId': session.thread})
        assert session.stop()[0][2] == 11
        session.dap.request('continue', {'threadId': session.thread})
        session.dap.event('terminated')


@pytest.mark.parametrize('kind', KINDS)
def test_panic_stops_inside_the_program(compiler, tmp_path, kind):  # noqa: F811
    need(kind)
    source, binary = build(compiler, tmp_path, PANICKING)
    with Session(kind, compiler, source, binary, stop_on_panic=True) as session:
        session.start([])
        frames = session.stop()
        mine = [f for f in frames if f[1] == str(source)]
        assert mine and mine[0][:3] == ('risky', str(source), 3), frames
        assert mine[1][:3] == ('main', str(source), 8), frames
        assert session.variables(mine[0][3])['limit'] == '7'
