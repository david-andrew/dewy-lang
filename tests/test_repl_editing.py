"""The prompt's editor at a terminal (compiler/repl_editor.dewy, compiler/repl_keys.dewy,
compiler/repl_highlight.dewy): the whole input is editable across its lines, Enter runs a complete
input from its last line, every encoding of Ctrl/Shift/Alt+Enter and a trailing backslash start a new
line, history keeps whole inputs (also in its file), bracketed paste goes in as it is, the input is
highlighted by the compiler's lexer unless NO_COLOR is set, and piped input reads as before.
docs/design/proposals/repl/round1.md has the design."""
import os
import subprocess

import pytest

from tests.repl_terminal import (ALT_ENTER, CTRL_C, CTRL_D, DOWN, END, ENTER, HOME, KITTY_CTRL_ENTER,
                                 KITTY_SHIFT_ENTER, PASTE_END, PASTE_START, UP, XTERM_CTRL_ENTER,
                                 XTERM_SHIFT_ENTER, Terminal)
from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.fixture
def term(compiler, tmp_path):
    opened = []

    def start(**options):
        t = Terminal(compiler, tmp_path, **options)
        opened.append(t)
        t.wait_text('>>>')
        return t

    yield start
    for t in opened:
        t.close()


def rows(t):
    with t.lock:
        return t.screen.text().split('\n')


def input_rows(t):
    """The rows from the last `>>>` down (the input being edited)."""
    lines = rows(t)
    start = max(i for i, line in enumerate(lines) if line.startswith('>>>'))
    return lines[start:]


def test_enter_on_an_unfinished_input_starts_a_line_and_earlier_lines_stay_editable(term):
    t = term()
    t.type(b'{let a=1' + ENTER, '...')
    t.type(b'let b=2' + ENTER, '... let b=2')
    t.type(b'a+b', '... a+b')
    # (back to the first line, then to the end of the last, and close the brace)
    t.send(UP + UP + END + b'0' + DOWN + DOWN + END + b'}')
    t.wait(lambda s: '... a+b}' in s.text(), 'the closing brace')
    assert input_rows(t) == ['>>> {let a=10', '... let b=2', '... a+b}']
    t.type(ENTER, '\n12\n')


def test_enter_on_an_earlier_line_of_a_complete_input_starts_a_line(term):
    t = term()
    t.type(b'1+2' + ALT_ENTER + b'40', '... 40')
    t.send(UP + END + ENTER)
    t.wait(lambda s: len(input_rows_of(s)) == 3, 'a third line')
    assert input_rows(t) == ['>>> 1+2', '...', '... 40']
    t.type(DOWN + END + b'+2' + ENTER, '\n42\n')


def input_rows_of(screen):
    """The rows from the last `>>>` down; none while a redraw has erased them and not yet drawn them."""
    lines = screen.text().split('\n')
    starts = [i for i, line in enumerate(lines) if line.startswith('>>>')]
    return lines[starts[-1]:] if starts else []


@pytest.mark.parametrize('key', [ALT_ENTER, b'\x1b\n', KITTY_CTRL_ENTER, KITTY_SHIFT_ENTER, b'\x1b[13;3u',
                                 XTERM_CTRL_ENTER, XTERM_SHIFT_ENTER, b'\x1b[27;3;13~'],
                         ids=['esc-cr', 'esc-lf', 'kitty-ctrl', 'kitty-shift', 'kitty-alt', 'xterm-ctrl',
                              'xterm-shift', 'xterm-alt'])
def test_each_new_line_key_breaks_a_complete_input(term, key):
    t = term()
    t.type(b'let a=40' + key, '...')
    assert input_rows(t) == ['>>> let a=40', '...']
    t.type(b'a+2' + ENTER, '\n42\n')


def test_a_trailing_backslash_continues_the_line(term):
    t = term()
    t.type(b'let b=40 + \\' + ENTER, '...')
    t.type(b'2' + ENTER, '>>> let b=40 + \\\n... 2')
    t.type(b'b' + ENTER, '\n42\n')


def test_new_lines_keep_indentation_and_a_closing_bracket_takes_it_back(term):
    t = term()
    t.type(b'f=(x)=>{' + ENTER, '...')
    t.type(b'let y=x+1' + ENTER, '...     let y=x+1')
    t.type(b'y*2' + ENTER, '...     y*2')
    t.type(b'}', '... }')
    assert input_rows(t) == ['>>> f=(x)=>{', '...     let y=x+1', '...     y*2', '... }']
    t.type(ENTER + b'f(20)' + ENTER, '\n42\n')


def test_history_recalls_whole_inputs_and_keeps_them_in_its_file(term, tmp_path):
    t = term()
    t.type(b'let n=[10' + ENTER, '...')
    t.type(b'32]' + ENTER, '>>>')
    t.type(b'n[0]+n[1]' + ENTER, '\n42\n')
    t.send(UP + UP)
    t.wait(lambda s: input_rows_of(s) == ['>>> let n=[10', '... 32]'], 'the two-line input')
    # (Down from the last line: the later input; again: the empty draft)
    t.send(DOWN)
    t.wait(lambda s: input_rows_of(s) == ['>>> n[0]+n[1]'], 'the later input')
    t.send(DOWN)
    t.wait(lambda s: input_rows_of(s) == ['>>>'], 'the draft')
    t.send(CTRL_D)
    assert t.process.wait(timeout=patience(30)) == 0
    assert (tmp_path / 'repl-history').read_bytes() == b'let n=[10\r\n32]\nn[0]+n[1]\n'
    # (a new prompt reads it back: Up twice, then Enter runs the recalled input again)
    t2 = term()
    t2.send(UP + UP)
    t2.wait(lambda s: input_rows_of(s) == ['>>> let n=[10', '... 32]'], 'the input from the file')
    t2.type(ENTER + b'n.length' + ENTER, '\n2\n')


def test_bracketed_paste_goes_in_as_it_is_and_waits_for_enter(term):
    t = term()
    block = b'let p=[\r    1\r    2]\r\nlet total=0\rloop v in p {total += v}\rtotal\r'
    t.send(PASTE_START + block + PASTE_END)
    t.wait(lambda s: '... total' in s.text(), 'the pasted block')
    assert input_rows(t) == ['>>> let p=[', '...     1', '...     2]', '... let total=0',
                             '... loop v in p {total += v}', '... total']
    assert '\n3\n' not in t.screen.text()
    t.type(ENTER, '\n3\n')


def test_input_is_highlighted_by_the_lexer(term):
    t = term()
    t.type(b'let s="hi" # note' + ALT_ENTER + b'if true {42} else {0x"ff" `', '`')
    with t.lock:
        raw = t.raw
    for painted in (b'\x1b[34mlet\x1b[0m', b'\x1b[33m"hi"\x1b[0m', b'\x1b[90m# note\x1b[0m', b'\x1b[35mif\x1b[0m',
                    b'\x1b[34mtrue\x1b[0m', b'\x1b[32m42\x1b[0m', b'\x1b[35melse\x1b[0m', b'\x1b[32m0x"ff"\x1b[0m',
                    b'\x1b[31m`\x1b[0m'):
        assert painted in raw, painted
    # (an unfinished string and block comment are coloured to the end)
    t.type(CTRL_C + b'"abc {1+', '{1+')
    t.type(CTRL_C + b'#{ open', 'open')
    with t.lock:
        raw = t.raw
    assert b'\x1b[33m"abc {1+\x1b[0m' in raw and b'\x1b[90m#{ open\x1b[0m' in raw


def test_terminal_modes_are_asked_for_while_reading_only(term):
    t = term()
    t.type(b'40+2' + ENTER, '\n42\n')
    t.wait(lambda s: s.text().endswith('>>>'), 'the next prompt')
    with t.lock:
        modes = list(t.screen.modes)
    on = [('?', '2004', 'h'), ('>', '4;1', 'm'), ('>', '1', 'u')]
    off = [('<', '', 'u'), ('>', '4', 'm'), ('?', '2004', 'l')]
    assert modes == on + off + on


def test_kitty_ctrl_keys_drop_the_input_and_quit(term):
    t = term()
    t.type(b'1+', '>>> 1+')
    t.type(b'\x1b[99;5u', '^C')  # (ctrl-c, as the kitty protocol sends it)
    t.send(b'\x1b[100;5u')       # (ctrl-d)
    assert t.process.wait(timeout=patience(30)) == 0


def test_no_color(term):
    t = term(env={'NO_COLOR': '1'})
    t.type(b'let s="hi" # note', 'note')
    with t.lock:
        assert t.screen.sgr == [] and b'\x1b[3' not in t.raw


def test_dumb_terminal_gets_no_requests_or_colour(term):
    t = term(env={'TERM': 'dumb'})
    t.type(b'let s="hi"' + ENTER, '>>> let s="hi"')
    with t.lock:
        assert t.screen.modes == [] and t.screen.sgr == []


def wrapped(text, width):
    return [text[i:i + width] for i in range(0, len(text), width)]


def test_long_lines_wrap_and_redraw_cleanly(term):
    t = term(cols=20)
    ones = '+'.join(['1'] * 16)
    # (the whole wrapped input: its last characters, `+1+1`, are on its first row too, so a
    # wait for them could return before the second row is drawn)
    t.send(ones.encode())
    t.wait(lambda s: input_rows_of(s) == wrapped('>>> ' + ones, 20), 'the wrapped input')
    # (a line break in the middle of the wrapped line, and an edit on it)
    t.send(HOME + b'40' + ALT_ENTER + b'2')
    t.wait(lambda s: input_rows_of(s) == ['>>> 40', *wrapped('... 2' + ones, 20)], 'the second line')
    t.type(ENTER, '\n36\n')
    # (exactly a row wide: the cursor waits at the start of the next row)
    # (the cursor moves after the text is drawn: wait for both)
    t.send(b'0123456789abcdef')
    t.wait(lambda s: 'cdef' in s.text() and (s.y, s.x) == (len(s.text().split('\n')), 0), 'the cursor at the next row')


def test_tab_indents_at_the_start_of_a_line_and_completes_after_text(term):
    t = term()
    t.type(b'let total_score=40' + ENTER, '>>>')
    t.type(b'{' + ENTER, '...')
    t.send(b'\x7f' * 4 + b'\t' + b'2')
    t.wait(lambda s: input_rows_of(s) == ['>>> {', '...     2'], 'the indented line')
    t.type(ENTER + b'}' + ENTER, '\n2\n')
    t.send(b'total_s\t')
    t.wait(lambda s: input_rows_of(s) == ['>>> total_score'], 'the completed name')
    t.type(b'+2' + ENTER, '\n42\n')


def test_piped_input_reads_as_before(compiler, tmp_path):
    """Piped (`dewy -i`), the prompt reads lines: no drawing, no colour, no terminal requests; an
    open bracket still continues the input."""
    (tmp_path / 'a.dewy').write_text('base = 40\n')
    run = subprocess.run([compiler, '-i', 'a.dewy'], input=b'let xs=[base\n2]\nxs.length\nxs[0]+xs[1]\n', cwd=tmp_path,
                         capture_output=True, timeout=patience(60), check=False,
                         env={**os.environ, 'TMPDIR': str(tmp_path), 'DEWY_REPL_HISTORY': ''})
    assert run.returncode == 0, run
    assert b'\x1b' not in run.stdout + run.stderr and run.stdout.split() == [b'2', b'42'], run
