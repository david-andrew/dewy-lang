"""The Dewy debug adapter (editors/vscode/core-adapter.js), driven as an editor drives it, over
CodeLLDB (dap_client.codelldb says where one is looked for; without one these skip)."""
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.dap_client import DapError, codelldb, stdio_adapter
from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]

PROGRAM = '''Point:type = [x:int y:int]
find = (xs:array<int> want:int):>int? => {
    loop i in 0..xs.length-1 {
        if xs[i] =? want {
            return i
        }
    }
    none
}
scale = (by:int):>int => {
    let p = Point(x=3 y=4)
    let f:float32 = 0.1
    let small:uint8 = 65
    let third = 1/3
    let ages = ["ann" -> 3 "bob" -> 5]
    let grid = [[1 2] [3 4]]
    let maybe:int? = none
    let text = "a\\nb"
    let pair = (1 "two")
    let add = (n:int):>int => n + by
    printl"{p} {f} {small} {third} {ages} {grid} {maybe} {text} {[pair]} {add(1)}"
    by
}
risky = (limit:int):>int => {
    if limit >=? 0 { panic("limit {limit} is too much") }
    limit
}
main = () => {
    let xs = [10 20 30]
    let at = find(xs 30)
    let n = scale(7)
    printl"{at} {n}"
    printl"{risky(n)}"
}
'''

SCRIPT = '''lines = ["3 4" "5 6"]
let total = 0
loop line in lines {
    total += line.length
}
printl"total {total}"
'''


def line(text, program=PROGRAM):
    return next(i + 1 for i, each in enumerate(program.splitlines()) if text in each)


class Editor:
    """an editor's side of one session"""

    def __init__(self, compiler, tmp_path, text, breakpoints=(), panics=True, args=(), **launch):  # noqa: F811
        if platform.system() != 'Linux' or platform.machine() != 'x86_64':
            pytest.skip('native Linux x86-64 required')
        if not codelldb() or not shutil.which('node'):
            pytest.skip('CodeLLDB and Node required')
        self.source = tmp_path / 'program.dewy'
        self.source.write_text(text)
        binary = tmp_path / 'program'
        built = subprocess.run([compiler, 'build', self.source, '-g', '-o', binary],
                               capture_output=True, text=True, timeout=patience(120), check=False)
        assert built.returncode == 0, built.stdout + built.stderr
        library = compiler.parent.parent / 'lib'
        self.process, self.dap = stdio_adapter(
            ['node', ROOT / 'editors/vscode/core-adapter.js', os.path.dirname(os.path.dirname(codelldb()))])
        self.capabilities = self.dap.request('initialize', {
            'clientID': 'test', 'adapterID': 'dewy-core', 'linesStartAt1': True, 'columnsStartAt1': True,
            'pathFormat': 'path', 'supportsVariableType': True})
        self.dap.send('launch', {
            'type': 'dewy-core', 'request': 'launch', 'name': 'test', 'program': str(self.source), 'binary': str(binary),
            'args': list(args), 'cwd': str(tmp_path), 'terminal': 'console',
            'printers': str(library / 'debug/dewy_lldb.py'), 'lib': str(library), **launch})
        self.dap.event('initialized')
        self.breakpoints = self.dap.request('setBreakpoints', {
            'source': {'path': str(self.source)},
            'breakpoints': [b if isinstance(b, dict) else {'line': b} for b in breakpoints]})['breakpoints']
        self.dap.request('setFunctionBreakpoints', {'breakpoints': []})
        self.dap.request('setExceptionBreakpoints', {'filters': ['panic'] if panics else []})
        self.dap.request('configurationDone')

    def stop(self):
        self.why = self.dap.event('stopped')
        frames = self.dap.request('stackTrace', {'threadId': self.why['threadId']})['stackFrames']
        self.frame = frames[0]['id']
        return [(f['name'], f['line']) for f in frames]

    def go(self, command='continue'):
        self.dap.request(command, {'threadId': self.why['threadId']})

    def scopes(self):
        return {s['name']: s['variablesReference'] for s in self.dap.request('scopes', {'frameId': self.frame})['scopes']}

    def list(self, reference):
        return self.dap.request('variables', {'variablesReference': reference})['variables']

    def locals(self):
        return {v['name']: v['value'] for v in self.list(next(iter(self.scopes().values())))}

    def evaluate(self, text, context='watch'):
        return self.dap.request('evaluate', {'expression': text, 'frameId': self.frame, 'context': context})['result']

    def close(self):
        try:
            self.dap.request('disconnect', {}, timeout=5)
        except (DapError, OSError):
            pass  # (the adapter leaves 0.5 s after `terminated`: a slow test finds it gone)
        self.process.kill()
        self.process.wait()


@pytest.fixture
def debug(compiler, tmp_path):  # noqa: F811
    open_ = []

    def start(*args, **options):
        editor = Editor(compiler, tmp_path, *args, **options)
        open_.append(editor)
        return editor
    yield start
    for editor in open_:
        editor.close()


def test_values_read_as_dewy_writes_them_and_open(debug):
    editor = debug(PROGRAM, [line('printl"{p}')])
    # (the stack: the program's own functions, not the code that starts it)
    assert editor.stop() == [('scale', line('printl"{p}')), ('main', line('scale(7)'))]
    values = editor.locals()
    assert values == {
        'by': '7', 'p': '[x=3 y=4]', 'f': '0.1', 'small': '65', 'third': '1/3', 'ages': '["ann" -> 3 "bob" -> 5]',
        'grid': '[[1 2] [3 4]]', 'maybe': 'none', 'text': '"a\\nb"', 'pair': '(1 "two")', 'add': '<function add>'}, values
    parts = {v['name']: v for v in editor.list(editor.scopes()['Locals'])}
    assert [(v['name'], v['value']) for v in editor.list(parts['grid']['variablesReference'])] == [('[0]', '[1 2]'), ('[1]', '[3 4]')]
    assert [(v['name'], v['value']) for v in editor.list(parts['ages']['variablesReference'])] == [('["ann"]', '3'), ('["bob"]', '5')]
    assert [(v['name'], v['value']) for v in editor.list(parts['p']['variablesReference'])] == [('x', '3'), ('y', '4')]
    # (what has no parts does not offer to open)
    assert not any(parts[name]['variablesReference'] for name in ('by', 'f', 'small', 'third', 'maybe', 'text', 'add'))
    assert (parts['f']['type'], parts['small']['type'], parts['by']['type']) == ('float32', 'uint8', 'int')


def test_expressions_are_dewy(debug):
    editor = debug(PROGRAM, [line('printl"{p}')])
    editor.stop()
    for text, value in [('p.x + by * 2', '17'), ('grid[1][0]', '3'), ('grid.length =? 2 and not (by <? 7)', 'true'),
                        ('ages["bob"]', '5'), ('text.length', '3'), ('maybe is? none', 'true'), ('by / 2', '7/2'),
                        ('p', '[x=3 y=4]'), ('3 in? grid[1]', 'true'), ('by not=? 7', 'false')]:
        assert editor.evaluate(text) == value, text
    for text, problem in [('nope', 'no variable `nope`'), ('add(1)', 'a call cannot run'), ('grid[9]', 'outside')]:
        with pytest.raises(DapError, match=problem):
            editor.evaluate(text, 'hover')


def test_a_condition_stops_where_it_holds(debug):
    at = line('if xs[i]')
    editor = debug(PROGRAM, [{'line': at, 'condition': 'i >? 0 and xs[i] =? 30'}], panics=False)
    assert editor.stop() == [('find', at), ('main', line('find(xs 30)'))]
    assert editor.locals() == {'xs': '[10 20 30]', 'want': '30', 'i': '2'}
    editor.go()
    editor.dap.event('terminated')


def test_a_panic_stops_on_its_line_with_its_message(debug):
    editor = debug(PROGRAM)
    assert editor.capabilities['exceptionBreakpointFilters'][0]['label'] == 'Panics'
    # (starting again is the editor's, which builds again)
    assert not editor.capabilities['supportsRestartRequest']
    assert editor.stop() == [('risky', line('panic(')), ('main', line('{risky(n)}'))]
    assert editor.why['reason'] == 'exception'
    told = editor.dap.request('exceptionInfo', {'threadId': editor.why['threadId']})
    assert (told['exceptionId'], told['description']) == ('panic', 'limit 7 is too much')
    assert editor.locals() == {'limit': '7'}


def test_steps_and_a_changed_variable(debug):
    editor = debug(PROGRAM, [line('find(xs 30)')], panics=False)
    editor.stop()
    editor.go('stepIn')
    name, at = editor.stop()[0]
    assert name == 'find' and at in (line('find = '), line('loop i'))
    editor.go('stepOut')
    editor.stop()
    for _ in range(3):
        editor.go('next')
        if editor.stop()[0] == ('main', line('printl"{at}')):
            break
    reference = editor.scopes()['Locals']
    assert editor.dap.request('setVariable', {'variablesReference': reference, 'name': 'n', 'value': '-1'})['value'] == '-1'
    with pytest.raises(DapError, match='only a number'):
        editor.dap.request('setVariable', {'variablesReference': reference, 'name': 'xs', 'value': '[]'})
    editor.go()
    editor.dap.event('terminated')
    output = ''.join(e['body']['output'] for e in editor.dap.events if e['event'] == 'output' and e['body'].get('category') == 'stdout')
    # (the program went on with it: -1 is no limit to panic at)
    assert re.search(r'2 -1\s+-1', output), output


def test_a_breakpoint_on_a_closing_brace_stays_in_its_function(debug):
    brace = line('    limit') + 1
    editor = debug(PROGRAM, [brace])
    assert editor.breakpoints[0]['line'] == brace - 1


def test_a_scripts_variables_are_listed_together(debug):
    editor = debug(SCRIPT, [line('total += ', SCRIPT)])
    assert editor.stop() == [('program.dewy', 4)]
    editor.go()
    editor.stop()
    assert editor.locals() == {'lines': '["3 4" "5 6"]', 'line': '"5 6"', 'total': '3'}


def test_the_console_says_what_the_program_said(debug):
    editor = debug(SCRIPT)
    editor.dap.event('terminated')
    said = [e['body']['output'] for e in editor.dap.events if e['event'] == 'output']
    assert ''.join(said).replace('\r', '') == 'total 6\nThe program exited with status 0.\n', said


def test_running_without_debugging_stops_nowhere(debug):
    editor = debug(SCRIPT, [line('total += ', SCRIPT)], noDebug=True)
    editor.dap.event('terminated')
    assert not [e for e in editor.dap.events if e['event'] == 'stopped']


def test_a_breakpoint_statement_stops_in_the_editor(debug):
    # (its own prompt, in the terminal, does not open)
    program = '''f = (x:int):>int => {
    let y = x * 2
    $breakpoint
    let z = y + 1
    z
}
main = () => {
    printl"{f(1)} {f(2)}"
}
'''
    editor = debug(program)
    for x in (1, 2):
        assert editor.stop()[0] == ('f', 3)
        assert (editor.why['reason'], editor.why['description']) == ('breakpoint', 'Paused on $breakpoint')
        assert editor.locals() == {'x': str(x), 'y': str(2 * x)}
        editor.go('next')
        assert editor.stop()[0] == ('f', 4)
        editor.go()
    editor.dap.event('terminated')
    assert '3 5' in ''.join(e['body']['output'] for e in editor.dap.events if e['event'] == 'output')


def test_a_breakpoint_statement_in_tasks_stops_each_in_the_editor(debug):
    program = '''work = (n:int):>int => {
    let y = n * 2
    $breakpoint
    y + 1
}
main = () => {
    concurrent {
        let a = spawn work(1)
        let b = spawn work(2)
    }
    printl"{a} {b}"
}
'''
    editor = debug(program)
    seen = []
    for _ in (1, 2):
        assert editor.stop()[0] == ('work', 3)
        seen.append(editor.locals()['n'])
        editor.go()
    editor.dap.event('terminated')
    said = ''.join(e['body']['output'] for e in editor.dap.events if e['event'] == 'output')
    assert sorted(seen) == ['1', '2'] and said.replace('\r', '') == '3 5\nThe program exited with status 0.\n', said
