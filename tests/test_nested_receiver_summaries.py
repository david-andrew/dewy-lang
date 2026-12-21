"""A method whose return type is inferred keeps a callee's contract over a nested field of its
receiver, `add = (n):>addr<(<? tree.nodes.length)>` then `parse = (n) => add(n)`, as it does for
a direct field: the call summary relates the result to `tree.nodes.length` after the call, or
before it (compiler/facts_summaries.dewy: post_field and upper_field may name a nested field;
fact_summary_length, fact_summary_kept_upper and the field loops project it with fact_record_field).
Every write that can shorten the array after the result is taken keeps the check: clear, pop,
reassigning the array or the record holding it, a mutating call through `@`, a method that
clears it, a `defer`, a return inside a loop, and a write by the caller after the call.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401

TEMPLATE = '''Tree:type = [nodes:array<int>=[]]
Parser:type = [
    tree:Tree=Tree[]
    add = (n:int):>addr<(<? tree.nodes.length)> => {
        let id = tree.nodes.length
        tree.nodes.push(n)
        return id
    }
    wipe_all = () => tree.nodes.clear()
    parse = (n:int) => {
BODY
    }
    lookup = ():>int => {
        let id = parse(42)
CALLER        return tree.nodes[id]
    }
]
wipe = (@xs:array<int>):>void => {xs.clear()}
main = () => {
    let p = Parser[]
    printl(p.lookup())
}
'''

PROVEN = {
    'direct': '        return add(n)',
    'grown after': '        let id = add(n)\n        tree.nodes.push(1)\n        return id',
}

KEPT = {
    'clear': '        let id = add(n)\n        tree.nodes.clear()\n        return id',
    'pop': '        let id = add(n)\n        let _ = tree.nodes.pop()\n        return id',
    'reassigned array': '        let id = add(n)\n        tree.nodes = []\n        return id',
    'reassigned record': '        let id = add(n)\n        tree = Tree[]\n        return id',
    'mutating call': '        let id = add(n)\n        wipe(@tree.nodes)\n        return id',
    'method': '        let id = add(n)\n        wipe_all()\n        return id',
    'defer': '        defer tree.nodes.clear()\n        return add(n)',
    'return in a loop': '        loop k in [0..3) {\n            let id = add(n)\n            tree.nodes.clear()\n            if k =? 1 {return id}\n        }\n        return add(n)',
}

LAST = '''Tree:type = [nodes:array<int>=[]]
Parser:type = [
    tree:Tree=Tree[]
    last = () => {
        if tree.nodes.length =? 0 {return 0}
        let i = tree.nodes.length - 1
WRITE
        i
    }
    lookup = ():>int => {
        if tree.nodes.length =? 0 {return 0}
        let i = last()
        return tree.nodes[i]
    }
]
main = () => {
    let p = Parser[]
    p.tree.nodes.push(5)
    printl(p.lookup())
}
'''


def run(compiler, tmp_path, source, *arguments):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *arguments, path], capture_output=True, text=True, cwd=tmp_path)


def program(body, caller=''):
    return TEMPLATE.replace('BODY', body).replace('CALLER', caller)


def proves(compiler, tmp_path, source, output):
    listed = run(compiler, tmp_path, '$runtime_checks\n' + source, 'check', '--obligations')
    assert listed.returncode == 0 and listed.stdout == '', listed.stdout + listed.stderr
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == output


def keeps(compiler, tmp_path, source):
    result = run(compiler, tmp_path, source, 'check')
    assert result.returncode != 0
    assert 'in bounds: `tree.nodes[' in result.stderr, result.stderr


@pytest.mark.parametrize('case', list(PROVEN))
def test_an_inferred_method_result_keeps_a_nested_field_contract(compiler, tmp_path, case):
    proves(compiler, tmp_path, program(PROVEN[case]), '42\n')


@pytest.mark.parametrize('case', list(KEPT))
def test_a_write_after_the_result_keeps_the_check(compiler, tmp_path, case):
    keeps(compiler, tmp_path, program(KEPT[case]))


def test_a_caller_write_after_the_call_keeps_the_check(compiler, tmp_path):
    keeps(compiler, tmp_path, program(PROVEN['direct'], '        tree.nodes.clear()\n'))


@pytest.mark.parametrize('write', ['', '        tree.nodes.push(0)\n'])
def test_a_bound_from_the_entry_length_proves_while_the_array_keeps_its_length(compiler, tmp_path, write):
    unguarded = LAST.replace('        if tree.nodes.length =? 0 {return 0}\n        let i', '        let i', 1)
    proves(compiler, tmp_path, unguarded.replace('WRITE\n', write), '5\n')


@pytest.mark.parametrize('write', ['let _ = tree.nodes.pop()', 'tree.nodes.clear()', 'tree = Tree[]'])
def test_a_bound_from_the_entry_length_keeps_the_check_after_a_shrink(compiler, tmp_path, write):
    keeps(compiler, tmp_path, LAST.replace('WRITE', '        ' + write))
