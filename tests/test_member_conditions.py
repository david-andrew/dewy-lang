"""A member's condition on its instance, `pop = (length >? 0):>T` (D82): the caller proves it,
across modules too, and its errors and hover print the bare form."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.waiting import patience

QUEUE = '''PQueue:type = <T>[
    items:array<T> = []
    length = ():>int64 => items.length
    pop = (length >? 0):>T => items.pop()
    peek = (length >? 0):>T => items[items.length - 1]
]
'''


def run(compiler, tmp_path, files, verb='run', *extra):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    return subprocess.run([compiler, verb, *extra, 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_client_in_another_module(compiler, tmp_path):
    main = '''from p"queue.dewy" import (PQueue)
main = () => {
    let q = PQueue<string>[["a" "b"]]
    if q.length >? 0 { printl(q.peek()) }
    loop q.length >? 0 { printl(q.pop()) }
}
'''
    result = run(compiler, tmp_path, {'queue.dewy': QUEUE, 'main.dewy': main})
    assert result.returncode == 0 and result.stdout == 'b\nb\na\n', result.stdout + result.stderr


def test_unchecked_client_is_rejected(compiler, tmp_path):
    main = 'from p"queue.dewy" import (PQueue)\ntake = (@q:PQueue<int64>):>int64 => q.pop()\nmain = () => { let q = PQueue<int64>[[1]] printl(take(@q)) }\n'
    result = run(compiler, tmp_path, {'queue.dewy': QUEUE, 'main.dewy': main}, 'check')
    assert result.returncode != 0 and 'main.dewy:2:37: error: cannot prove refinement `q.length >? 0`' in result.stderr, result.stderr


@pytest.mark.parametrize('release', [False, True])
def test_runtime_checks_on_a_local(compiler, tmp_path, release):
    main = QUEUE + '''main = () => {
    $runtime_checks
    let q = PQueue<int64>[[1]]
    q.items.clear()
    printl(q.pop())
}
'''
    extra = ['--release'] if release else []
    result = run(compiler, tmp_path, {'main.dewy': main}, 'run', *extra)
    assert result.returncode == 101, result.stdout + result.stderr
    assert 'refinement failed: `q.length >? 0`' in result.stderr, result.stderr


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_member_condition_hovers(client, tmp_path):
    source = QUEUE + 'use = (q:PQueue<int64>):>int64 => q.peek()\nmain = () => printl(use(PQueue<int64>[[1]]))\n'
    found = messages(client, tmp_path, source, later=True)
    assert any('cannot prove refinement `q.length >? 0` for `q.peek()`' in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', source, 'q.peek()', 0))
    assert 'cannot prove refinement `q.length >? 0`' in hovered, hovered
    declared = hover_text(client, at(tmp_path / 'main.dewy', source, 'peek = (', 1))
    assert 'PQueue<int64>.peek=(length >? 0):>int64' in declared, declared


def test_parameter_relation_hovers(client, tmp_path):
    source = '''Grid:type = [
    cells:array<int64> = []
    swap = (i:int64<0 <=? i <? cells.length> j:int64<0 <=? j <? cells.length> i not=? j):>void => {
        let t = cells[i]
        cells[i] = cells[j]
        cells[j] = t
    }
]
main = () => {
    let g = Grid[[1 2 3]]
    g.swap(1 1)
}
'''
    found = messages(client, tmp_path, source, later=True)
    assert any('refinement refuted' in m for m in found), found
    declared = hover_text(client, at(tmp_path / 'main.dewy', source, 'swap = (', 1))
    assert 'Grid.swap=(i:int64<0 <=? i <? cells.length> j:int64<0 <=? j <? cells.length> i not=? j):>void' in declared, declared


def test_flag_condition_hovers(client, tmp_path):
    source = '''Door:type = [
    open:bool = true
    close = (open =? true):>void => { open = false }
]
main = () => {
    let d = Door[]
    if d.open {
        d.close()
        d.close()
    }
}
'''
    found = messages(client, tmp_path, source, later=True)
    reason = 'refinement refuted: d violates the declared contract'
    flag = 'note: `d.open` is false'
    assert any(reason in m and flag in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', source, 'd.close()\n    }', 0))
    assert reason in hovered and flag in hovered, hovered
    declared = hover_text(client, at(tmp_path / 'main.dewy', source, 'close = (', 1))
    assert 'Door.close=(open =? true):>void' in declared, declared


def test_plain_record_condition_hovers(client, tmp_path):
    source = '''Box:type = [
    count:int64 = 1
    take = (count >? 0):>void => { count -= 1 }
]
main = () => {
    let b = Box[]
    if b.count >? 0 { b.take() }
}
'''
    messages(client, tmp_path, source)
    declared = hover_text(client, at(tmp_path / 'main.dewy', source, 'take = (', 1))
    assert 'Box.take=(count >? 0):>void' in declared, declared
