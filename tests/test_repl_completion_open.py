"""Tab completion at the prompt inside an unfinished input (compiler/repl_drive.dewy
repl_completions, compiler/repl_ops.dewy repl_scope): the probe closes the brackets still open
around the cursor, so the names visible there complete: earlier bindings, a block's own bindings, a
function's parameters, inside braces, parentheses and brackets."""
import pytest

from tests.repl_pty import run_repl
from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize('typed, shown', [
    # (an earlier binding, from inside an open block)
    ('let total_score=40\n{\ntotal_s\t+2\n}\n', '42'),
    # (the block's own binding)
    ('{\nlet inner_value=40\ninner_v\t+2\n}\n', '42'),
    # (a function's parameter, in its unfinished body: typed, and generic, whose body the checker
    # sees only when it is called)
    ('f=(width_px:int)=>{\nwidth\t*2\n}\nf(21)\n', '42'),
    ('f=(width_px)=>{\nwidth\t*2\n}\nf(21)\n', '42'),
    # (in a generic body: a parameter, a local, a session name, a result type and `@`)
    ('let total_score=40\nf=(@seen_items:array<int> extra_v):>int=>{\nlet local_v=1\n'
     'seen_i\t.length+extra\t+local\t+total_s\t\n}\nlet xs:array<int>=[]\nf(@xs 1)\n', '42'),
    # (nested blocks, then a loop's binding)
    ('{\nlet outer_total=0\nloop item_value in [20 22] {\nouter_total += item_v\t\n}\nouter_t\t\n}\n', '42'),
    # (open parentheses and brackets on one line)
    ('let total_score=40\n(total_s\t+2)\n', '42'),
    ('let total_score=40\n[total_s\t 2].length\n', '2'),
], ids=['block', 'block-binding', 'typed-parameter', 'generic-parameter', 'generic-body', 'nested-loop',
                       'parens', 'brackets'])
def test_completion_inside_open_brackets(compiler, tmp_path, typed, shown):
    ran = run_repl(compiler, typed + ':quit\n', tmp_path)
    assert ran.returncode == 0 and ran.stdout.split()[-1:] == [shown], ran.stdout + ran.stderr
    assert 'error' not in ran.stderr, ran.stderr


def test_completion_in_unfinished_text_changes_nothing(compiler, tmp_path):
    """Inside an unclosed string there is nothing to close: Tab adds nothing, as before."""
    ran = run_repl(compiler, 'let total_score=40\n"total_s\t"\n:quit\n', tmp_path)
    assert ran.returncode == 0 and ran.stdout.split() == ['"total_s"'], ran.stdout + ran.stderr
