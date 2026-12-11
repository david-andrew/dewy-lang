"""The line editor preserves a prompt printed by the caller before readl()."""

from tests.support import compiler  # noqa: F401
from tests.test_readl_tty import _build, _run_pty_session


def test_readl_edits_after_a_printed_prompt(compiler, tmp_path):
    binary = _build(compiler, tmp_path, 'printed_prompt', '''
main = () => {
    print("name? ")
    let name = readl() or_throw
    printl("hi {name}")
}
''')
    anchor = b'name? \x1b[s\x1b[u\x1b[K\x1b[u'
    # Insert the missing letter after the first character, then submit.
    rc, stderr, terminal, before, after = _run_pty_session(
        binary, [b'Aa\x1b[Dd\r'], prompt_marker=anchor)
    assert rc == 0, stderr
    assert terminal.startswith(anchor)
    redraws, greeting = terminal.rsplit(b'hi Ada', 1)
    assert b'\x1b[uAda\x1b[K\x1b[u\x1b[3C' in redraws
    assert b'\r' not in redraws.rstrip(b'\r\n')
    assert greeting == b'\r\n'
    assert before == after
