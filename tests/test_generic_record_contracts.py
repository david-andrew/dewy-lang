"""Generic record contracts, `q:PQueue<T q.length >? 0>`: the condition after a program's
own generic type's arguments parses as array's does (compiler/dewy_reader.dewy, the refined
application), a generic record's members unfold for any T (compiler/refine_rare.dewy
ref_unfold_path, ref_member_of, ref_field_type), and under `$runtime_checks` the default
build checks a `@` record argument at the call (compiler/x64_baseline.dewy bl_eval_call
declines the call to lower_group's check)."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.waiting import patience

QUEUE = '''PQueue:type = <T>[items:array<T> = []
    length = ():>int64 => items.length
]
pop = <T>(@q:PQueue<T q.length >? 0>):>T => q.items.pop()
peek = <T>(q:PQueue<T q.length >? 0>):>T => q.items[q.items.length - 1]
'''


def run(compiler, tmp_path, files, verb='run', *extra):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    return subprocess.run([compiler, verb, *extra, 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_client_in_another_module(compiler, tmp_path):
    main = '''from p"queue.dewy" import (PQueue pop peek)
main = () => {
    let q = PQueue<string>[["a" "b"]]
    if q.length >? 0 { printl(peek(q)) }
    loop q.length >? 0 { printl(pop(@q)) }
}
'''
    result = run(compiler, tmp_path, {'queue.dewy': QUEUE, 'main.dewy': main})
    assert result.returncode == 0 and result.stdout == 'b\nb\na\n', result.stdout + result.stderr


def test_unchecked_generic_caller_is_rejected(compiler, tmp_path):
    main = 'from p"queue.dewy" import (PQueue pop)\ntake = <T>(@q:PQueue<T>):>T => pop(@q)\nmain = () => { let q = PQueue<int64>[[1]] printl(take(@q)) }\n'
    result = run(compiler, tmp_path, {'queue.dewy': QUEUE, 'main.dewy': main}, 'check')
    assert result.returncode != 0 and 'main.dewy:2:37: error: cannot prove refinement `q.length >? 0`' in result.stderr, result.stderr


@pytest.mark.parametrize('release', [False, True])
def test_runtime_checks_on_a_local(compiler, tmp_path, release):
    main = QUEUE + '''main = () => {
    $runtime_checks
    let q = PQueue<int64>[[1]]
    q.items.clear()
    printl(pop(@q))
}
'''
    extra = ['--release'] if release else []
    result = run(compiler, tmp_path, {'main.dewy': main}, 'run', *extra)
    assert result.returncode == 101, result.stdout + result.stderr
    assert 'refinement failed: `q.length >? 0` (observed: q.length was 0)' in result.stderr, result.stderr


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_generic_contract_hovers(client, tmp_path):
    source = QUEUE + 'use = (q:PQueue<int64>):>int64 => peek(q)\nmain = () => printl(use(PQueue<int64>[[1]]))\n'
    found = messages(client, tmp_path, source, later=True)
    assert any('cannot prove refinement `q.length >? 0` for `peek(q)`' in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', source, 'peek(q)', 5))
    assert 'cannot prove refinement `q.length >? 0`' in hovered, hovered
