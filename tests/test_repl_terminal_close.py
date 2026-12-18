"""The pseudo-terminal harness (tests/repl_terminal.py) closes a terminal only after its reader thread
has ended: a reader still running past the close would read from the next terminal opened (its fd
number reused) and take that prompt's output, which then waits for a '>>>' it never sees."""
import time

from tests.repl_terminal import Terminal
from tests.support import compiler  # noqa: F401


def test_a_closed_terminals_reader_leaves_the_next_terminal_alone(compiler, tmp_path):
    t = Terminal(compiler, tmp_path)
    t.wait_text('>>>')
    feed = t.screen.feed

    def slow(data):  # (a reader the scheduler holds back, as under load, with the quit's output)
        time.sleep(0.5)
        feed(data)

    t.screen.feed = slow
    t.close()
    assert not t.reader.is_alive()
    u = Terminal(compiler, tmp_path)
    try:
        u.wait_text('>>>', timeout=5)
    finally:
        u.close()
