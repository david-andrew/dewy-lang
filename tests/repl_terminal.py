"""Drive the interactive prompt as a terminal user would: standard input, output and error all on one
pseudo-terminal of a set size, keys sent as a terminal sends them, and what the prompt draws
replayed on a small screen model (the cursor moves, line wrapping and erasing the prompt uses), so
tests can look at the screen and the cursor, not at the bytes that drew them.
"""
import fcntl
import os
import re
import signal
import struct
import subprocess
import termios
import threading
import time

import pytest

from tests.repl_pty import close_master
from tests.waiting import patience

# keys, as terminals send them
ENTER = b'\r'
ALT_ENTER = b'\x1b\r'
KITTY_CTRL_ENTER = b'\x1b[13;5u'
KITTY_SHIFT_ENTER = b'\x1b[13;2u'
XTERM_CTRL_ENTER = b'\x1b[27;5;13~'
XTERM_SHIFT_ENTER = b'\x1b[27;2;13~'
UP, DOWN, RIGHT, LEFT = b'\x1b[A', b'\x1b[B', b'\x1b[C', b'\x1b[D'
HOME, END = b'\x1b[H', b'\x1b[F'
CTRL_C, CTRL_D = b'\x03', b'\x04'
PASTE_START, PASTE_END = b'\x1b[200~', b'\x1b[201~'

CSI = re.compile(rb'\x1b\[([<>=?]?)([0-9;:]*)([ -/]*)([@-~])')
CSI_START = re.compile(rb'\x1b(\[[<>=?]?[0-9;:]*[ -/]*)?')  # (an escape sequence cut short)


class Screen:
    """Just enough of a terminal for the prompt's drawing: text wraps at the width (with the
    deferred wrap real terminals have), CR, LF, cursor moves, erase in line and display; colour and
    mode requests are recorded, not drawn."""

    def __init__(self, rows, cols):
        self.rows, self.cols = rows, cols
        self.lines = [[' '] * cols for _ in range(rows)]
        self.y = self.x = 0
        self.pending_wrap = False
        self.rest = b''  # (bytes of an unfinished escape sequence or character)
        self.modes = []  # (private marker, parameters, final) of mode requests
        self.sgr = []

    def _scroll(self):
        self.lines.pop(0)
        self.lines.append([' '] * self.cols)

    def _newline(self):
        if self.y == self.rows - 1:
            self._scroll()
        else:
            self.y += 1

    def put(self, ch):
        if self.pending_wrap:
            self.x = 0
            self._newline()
            self.pending_wrap = False
        self.lines[self.y][self.x] = ch
        if self.x == self.cols - 1:
            self.pending_wrap = True
        else:
            self.x += 1

    def feed(self, data):
        # (a read can end inside an escape sequence or a character: the rest is kept for the next)
        raw = self.rest + data
        self.rest = b''
        i = 0
        while i < len(raw):
            if raw[i] == 0x1b:
                m = CSI.match(raw, i)
                if m:
                    self._csi(m.group(1).decode(), m.group(2).decode(), m.group(4).decode())
                    i = m.end()
                    continue
                if CSI_START.fullmatch(raw, i):
                    self.rest = raw[i:]
                    return
                i += 2
                continue
            # (one character, by its UTF-8 bytes)
            n = 1
            while i + n < len(raw) and raw[i + n] & 0xC0 == 0x80:
                n += 1
            lead = raw[i]
            if i + n == len(raw) and lead >= 0xC0 and n < (2 if lead < 0xE0 else 3 if lead < 0xF0 else 4):
                self.rest = raw[i:]
                return
            ch = raw[i:i + n].decode(errors='replace')
            i += n
            if ch == '\r':
                self.x, self.pending_wrap = 0, False
            elif ch == '\n':
                self._newline()
                self.pending_wrap = False
            elif ch == '\b':
                self.x = max(0, self.x - 1)
            elif ch >= ' ':
                self.put(ch)

    def _csi(self, marker, params, final):
        if marker:
            self.modes.append((marker, params, final))
            return
        nums = [int(p) if p else 0 for p in params.split(';')] if params else []
        n = max(1, nums[0]) if nums else 1
        if final != 'm':
            self.pending_wrap = False
        if final == 'A':
            self.y = max(0, self.y - n)
        elif final == 'B':
            self.y = min(self.rows - 1, self.y + n)
        elif final == 'C':
            self.x = min(self.cols - 1, self.x + n)
        elif final == 'D':
            self.x = max(0, self.x - n)
        elif final == 'H':
            self.y = (nums[0] - 1) if nums and nums[0] else 0
            self.x = (nums[1] - 1) if len(nums) > 1 and nums[1] else 0
        elif final == 'J':
            what = nums[0] if nums else 0
            if what == 0:
                self.lines[self.y][self.x:] = [' '] * (self.cols - self.x)
                for y in range(self.y + 1, self.rows):
                    self.lines[y] = [' '] * self.cols
            elif what == 2:
                self.lines = [[' '] * self.cols for _ in range(self.rows)]
        elif final == 'K':
            self.lines[self.y][self.x:] = [' '] * (self.cols - self.x)
        elif final == 'm':
            self.sgr.append(params)

    def text(self):
        return '\n'.join(''.join(line).rstrip() for line in self.lines).rstrip('\n')


class Terminal:
    """The prompt on a pseudo-terminal of rows x cols; send keys, wait for the screen."""

    def __init__(self, compiler, cwd, rows=24, cols=80, env=None, args=()):
        if os.name == 'nt':
            pytest.skip('the prompt is driven through a POSIX pseudo-terminal')
        import pty
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))
        environment = {**os.environ, 'NO_COLOR': None, 'DEWY_REPL_HISTORY': str(cwd / 'repl-history'), 'TERM': 'xterm-256color',
                       **(env or {})}
        for key in [k for k, v in environment.items() if v is None]:
            del environment[key]
        self.process = subprocess.Popen([compiler, *args], cwd=cwd, env=environment, stdin=slave, stdout=slave,
                                        stderr=slave, start_new_session=True)
        os.close(slave)
        self.screen = Screen(rows, cols)
        self.raw = b''
        self.lock = threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        while True:
            try:
                data = os.read(self.master, 65536)
            except OSError:
                return
            if not data:
                return
            with self.lock:
                self.raw += data
                self.screen.feed(data)

    def send(self, keys):
        os.write(self.master, keys)

    def wait(self, predicate, what, timeout=30):
        end = time.monotonic() + patience(timeout)
        while time.monotonic() < end:
            with self.lock:
                if predicate(self.screen):
                    return
            time.sleep(0.02)
        with self.lock:
            raise AssertionError(f'waited for {what}; the screen:\n{self.screen.text()}\nraw: {self.raw[-2000:]!r}')

    def wait_text(self, needle, timeout=30):
        self.wait(lambda s: needle in s.text(), repr(needle), timeout)

    def type(self, keys, settle):
        """Send keys and wait until the screen shows settle."""
        self.send(keys)
        self.wait_text(settle)

    def prompt_line(self):
        with self.lock:
            return ''.join(self.screen.lines[self.screen.y]).rstrip()

    def close(self):
        with self.lock:
            raw = self.raw
        try:
            self.send(b'\x04')  # (ctrl-d: a prompt still reading ends)
            self.process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            pass
        finally:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            self.process.wait(timeout=patience(10))
            close_master(self.master, self.reader)
        return raw
