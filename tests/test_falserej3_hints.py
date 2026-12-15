"""Two error messages that misnamed what they were about, as they reach the editor: a literal
record argument's contract names the record as written (compiler/witness_ops.dewy
wit_refinement), and a bare call of a type's member that a splat import brought with its type
says to call it on the value (compiler/expr_hints.dewy member_call_hint, called from
compiler/unresolved_call_names.dewy)."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.waiting import patience

STACK = '''Stack:type = [items:array<int>
  length = ():>int64 => items.length ]
peek = (s:Stack<s.length >? 0>):>int => s.items[0]
main = () => printl(peek(Stack[[]]))
'''

BOX = '''Box:type = <T>[items:array<T>
    get = (i:int64):>T | none => if 0 <=? i and i <? items.length { items[i] } else { none }
    count_items = ():>int64 => items.length
]
'''

BARE = '''import p"box.dewy"
main = () => {
    let xs = Box<int>[[1 2 3]]
    printl(get(xs 0) ?? 0)
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_literal_record_argument_hovers_as_written(client, tmp_path):
    found = messages(client, tmp_path, STACK, later=True)
    text = '\n'.join(found)
    assert 'refinement refuted: Stack[[]] violates the declared contract' in text, found
    assert '`Stack[[]].length` is 0' in text, found
    assert 'the value' not in text, found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', STACK, 'Stack[[]]', 1))
    assert 'refinement refuted: Stack[[]] violates the declared contract' in hovered, hovered


def test_bare_member_call_hovers_as_a_method(client, tmp_path):
    (tmp_path / 'box.dewy').write_text(BOX)
    found = messages(client, tmp_path, BARE)
    expected = "unknown function 'get' (it is a member of Box: call it on the value, `xs.get(0)`)"
    assert any(expected in m for m in found), found
    assert not any('does not import' in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', BARE, 'get(xs', 1))
    assert expected in hovered, hovered


def check(compiler, tmp_path, main):
    (tmp_path / 'box.dewy').write_text(BOX)
    (tmp_path / 'main.dewy').write_text(main)
    return subprocess.run([compiler, 'check', 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_member_call_forms(compiler, tmp_path):
    result = check(compiler, tmp_path, BARE.replace('get(xs 0)', 'get(xs 1 + 1)'))
    assert "call it on the value, `xs.get(1 + 1)`" in result.stderr, result.stderr
    result = check(compiler, tmp_path, BARE.replace('printl(get(xs 0) ?? 0)', 'printl(count_items(xs))'))
    assert "unknown function 'count_items' (it is a member of Box: call it on the value, `xs.count_items()`)" in result.stderr, result.stderr


def test_free_function_keeps_the_import_hint(compiler, tmp_path):
    (tmp_path / 'other.dewy').write_text('helper = (x:int64):>int64 => x + 1\n')
    (tmp_path / 'lib.dewy').write_text('import p"other.dewy"\nuse = ():>int64 => helper(1)\n')
    (tmp_path / 'main.dewy').write_text('import p"lib.dewy"\nmain = () => printl(helper(2))\n')
    result = subprocess.run([compiler, 'check', 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)
    assert 'which this file does not import' in result.stderr, result.stderr
    assert 'member of' not in result.stderr, result.stderr
