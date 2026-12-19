"""What a library offers its clients across modules.

Record contracts (compiler/refine_rare.dewy ref_unfold_path, ref_record_entry_contracts;
refine_predicates.dewy, type_refinement.dewy, checks_type_hooks.dewy, nd_contract_query.dewy,
refine_ops.dewy ref_entry_checks_ensure, lower_group.dewy, x64_baseline.dewy,
function_value_checks.dewy, witness_ops.dewy wit_member_spellings): a library's `pop` on a
record takes `@s:Stack<s.length >? 0>`, and a client in another module proves it with its
own check. Library panics (directive_ops.dewy dir_library_panic): a client's opt-in message
names the function it called and, for a check on the arguments alone, the condition in the
client's own names; never the library's helpers, fields or lines.
"""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

STACK = '''Stack:type = [items:array<int>
  length = ():>int64 => items.length ]
peek = (s:Stack<s.length >? 0>):>int => s.items[0]
pop = (@s:Stack<s.length >? 0>):>int => s.items.pop()
'''

BAG = '''$runtime_checks
Bag:type = [items:array<int> count:int64]
nth = (b:Bag i:int64):>int => b.items[i]
at = (xs:array<int> i:int64):>int => xs[i]
deep = (xs:array<int>):>int => helper(xs)
helper = (ys:array<int>):>int => ys[2]
two = (xs:array<int>):>array<int length=2> => xs
__index__ = (b:Bag i:int64):>int => b.items[i]
'''


def run(compiler, tmp_path, files, *arguments):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    return subprocess.run([compiler, *arguments, 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_record_contract_across_modules(compiler, tmp_path):
    main = '''from p"stack.dewy" import Stack, peek, pop
main = () => {
    let s = Stack[[1 2 3]]
    loop s.length >? 0 { printl(pop(@s)) }
    let t = Stack[[8]]
    if t.length >? 0 printl(peek(t))
}
'''
    result = run(compiler, tmp_path, {'stack.dewy': STACK, 'main.dewy': main}, 'run')
    assert result.returncode == 0 and result.stdout == '3\n2\n1\n8\n', result.stdout + result.stderr


def test_record_contract_unchecked_client(compiler, tmp_path):
    main = '''from p"stack.dewy" import Stack, pop
main = () => {
    let s = Stack[[1]]
    printl(pop(@s))
    printl(pop(@s))
}
'''
    result = run(compiler, tmp_path, {'stack.dewy': STACK, 'main.dewy': main}, 'check')
    assert result.returncode != 0 and 'main.dewy:5:17: error: cannot prove refinement `s.length >? 0`' in result.stderr, result.stderr
    # (the contract as the library wrote it, not the field it reads)
    assert 'help: check it first (`if s.length >? 0' in result.stderr and 's.items.length' not in result.stderr, result.stderr


def library_error(compiler, tmp_path, body):
    main = 'from p"bag.dewy" import Bag, nth, at, deep, two\n' + body
    result = run(compiler, tmp_path, {'bag.dewy': BAG, 'main.dewy': main}, 'check')
    assert result.returncode != 0, result.stdout + result.stderr
    assert 'bag.dewy' not in result.stderr and 'helper' not in result.stderr, result.stderr
    return result.stderr


def test_library_check_names_the_function(compiler, tmp_path):
    err = library_error(compiler, tmp_path, 'main = () => printl(nth(Bag[[1 2] 2] 1))\n')
    assert 'error: calling `nth` may panic: a check inside `nth` in its module can fail at run time (index is in bounds), and this scope has no runtime checks (no traps): opt in by writing `$runtime_checks`' in err, err
    assert 'items' not in err, err


def test_library_check_on_arguments_names_the_condition(compiler, tmp_path):
    err = library_error(compiler, tmp_path, 'pick = (values:array<int> n:int64):>int => at(values n)\nmain = () => printl(pick([1 2 3] 1))\n')
    assert 'error: calling `at` may panic: it needs `0 <=? n <? values.length`, which it checks at run time' in err, err
    assert 'state it where `at` declares its parameters so each caller proves it, or opt in' in err, err


def test_library_check_in_a_helper(compiler, tmp_path):
    err = library_error(compiler, tmp_path, 'main = () => printl(deep([1 2 3]))\n')
    assert 'error: calling `deep` may panic: a check inside `deep` in its module can fail at run time' in err, err


def test_library_index_operator(compiler, tmp_path):
    err = library_error(compiler, tmp_path, 'main = () => {\n    let b = Bag[[1 2 3] 3]\n    printl(b[0])\n}\n')
    assert 'error: indexing with `[]` may panic: a check inside `__index__`, which it calls, in its module can fail at run time' in err, err


def test_library_opted_in_client_runs(compiler, tmp_path):
    main = 'from p"bag.dewy" import Bag, nth\nmain = () => {\n    $runtime_checks\n    printl(nth(Bag[[1 2] 2] 1))\n}\n'
    result = run(compiler, tmp_path, {'bag.dewy': BAG, 'main.dewy': main}, 'run')
    assert result.returncode == 0 and result.stdout == '2\n', result.stdout + result.stderr


def test_fixed_size_condition_and_literal_words(compiler, tmp_path):
    # (a check whose text is "…: `xs.length =? 2` may be false here": the condition in the
    # client's names; with a literal argument, the check's words instead)
    err = library_error(compiler, tmp_path, 'pick = (values:array<int>):>int => two(values)[0]\nmain = () => printl(pick([1 2]))\n')
    assert 'calling `two` may panic: it needs `values.length =? 2`, which it checks at run time' in err, err
    err = library_error(compiler, tmp_path, 'main = () => printl(two([1])[0])\n')
    assert 'a check inside `two` in its module can fail at run time (fixed-size array conversion needs 2 elements)' in err, err
