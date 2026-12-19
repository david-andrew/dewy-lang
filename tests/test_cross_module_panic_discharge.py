"""A no-traps caller may call another module's function that keeps run-time checks when its
facts give every check: the callee's own analysis lifts each check to its parameters' entry
values (facts_preconds.dewy, facts_panic_discharge.dewy), the caller's facts at the call give
them (facts_capture.dewy, facts_slice_prep.dewy; a store lifts as a load, facts_routes.dewy), and the call's panic edge is dropped
(panic_inventory.dewy, directive_ops.dewy dir_call_discharged). Every way the callee could
still fail at this call keeps the error.
"""
import subprocess

from tests.support import compiler

LIB = '''$runtime_checks
head = (p:array<int64>):>int64 => p[0]
fourth = (p:array<int64>):>int64 => p[3]
at = (xs:array<int64> i:int64):>int64 => xs[i]
second_of = (_a:array<int64> b:array<int64>):>int64 => b[0]
branchy = (p:array<int64> flag:bool):>int64 => if flag p[2] else 0
loud = (p:array<int64>):>int64 => {
    if p.length >? 5 {panic("too long")}
    p[0]
}
inner = (p:array<int64>):>int64 => p[0]
via = (p:array<int64>):>int64 => inner(p)
popper = (@p:array<int64>):>int64 => {
    p.pop();
    p[0]
}
first = (@p:array<uint8>):>int64 => {
    p[0] = 1
    1
}
'''


UTF8 = '''$runtime_checks
encode_rune = (@p:array<uint8> r:int64):>int64 => {
    if r <? 0x80 {
        p[0] = uint8<overflow='wrap'>(r)
        return 1
    }
    p[3] = uint8<overflow='wrap'>(0x80 | (r & 0x3F))
    p[2] = uint8<overflow='wrap'>(0x80 | ((r >> 6) & 0x3F))
    p[1] = uint8<overflow='wrap'>(0x80 | ((r >> 12) & 0x3F))
    p[0] = uint8<overflow='wrap'>(0xF0 | (r >> 18))
    4
}
'''


def run(compiler, tmp_path, body):
    (tmp_path / 'lib.dewy').write_text(LIB)
    main = tmp_path / 'main.dewy'
    main.write_text('from p"lib.dewy" import (head fourth at second_of branchy loud via popper first)\n'
                    'main = () => {\n' + body + '\n}\n')
    return subprocess.run([compiler, main], capture_output=True, text=True, cwd=tmp_path)


def accepted(compiler, tmp_path, body, out):
    result = run(compiler, tmp_path, body)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == out, result.stdout


def rejected(compiler, tmp_path, body, needle):
    result = run(compiler, tmp_path, body)
    assert result.returncode != 0, result.stdout
    assert 'may panic' in result.stderr and needle in result.stderr, result.stderr


def test_a_guard_before_the_call_meets_the_callees_check(compiler, tmp_path):
    accepted(compiler, tmp_path, '    let buf = [1 2 3]\n    if buf.length >? 0 {printl(head(buf))}', '1')


def test_a_mutable_argument_meets_the_callees_check(compiler, tmp_path):
    accepted(compiler, tmp_path, '    let buf:array<uint8> = [0 0 0]\n    if buf.length >? 0 {printl(first(@buf))}', '1')


def test_a_literal_long_enough_meets_a_later_index(compiler, tmp_path):
    accepted(compiler, tmp_path, '    printl(fourth([1 2 3 4]))', '4')


def test_an_index_parameter_the_caller_bounds(compiler, tmp_path):
    accepted(compiler, tmp_path, '    let xs = [5 6 7]\n    let i = xs.length - 1\n    printl(at(xs i))', '7')


def test_a_literal_too_short_keeps_the_error(compiler, tmp_path):
    rejected(compiler, tmp_path, '    printl(fourth([1 2 3]))', 'calling `fourth`')


def test_no_guard_keeps_the_error(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let buf:array<int64> = []\n    printl(head(buf))', 'it needs `buf.length >? 0`')


def test_a_guard_on_the_wrong_parameter_keeps_the_error(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let a = [1]\n    let b:array<int64> = []\n    if a.length >? 0 {printl(second_of(a b))}',
             'it needs `b.length >? 0`')


def test_a_check_under_a_branch_is_needed_on_every_call(compiler, tmp_path):
    accepted(compiler, tmp_path, '    let b = [1 2 3]\n    printl(branchy(b true))', '3')
    rejected(compiler, tmp_path, '    let b = [1 2]\n    printl(branchy(b false))', 'it needs `b.length >? 2`')


def test_encode_rune_writes_after_a_length_guard(compiler, tmp_path):
    (tmp_path / 'utf8.dewy').write_text(UTF8)
    main = tmp_path / 'main.dewy'
    for guard, ok in (('3', True), ('2', False)):
        main.write_text('from p"utf8.dewy" import (encode_rune)\n'
                        f'write = (@buf:array<uint8>):>void => if buf.length >? {guard} {{printl(encode_rune(@buf 0x1F600))}}\n'
                        'main = () => {\n    let buf:array<uint8> = [0 0 0 0 0]\n    write(@buf)\n}\n')
        result = subprocess.run([compiler, main], capture_output=True, text=True, cwd=tmp_path)
        if ok:
            assert result.returncode == 0 and result.stdout.strip() == '4', result.stderr
        else:
            assert result.returncode != 0 and 'it needs `buf.length >? 3`' in result.stderr, result.stderr


def test_the_message_names_the_need_the_call_lacks(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let xs = [1 2 3]\n    let i = xs.length\n    printl(at(xs i))', 'it needs `i <? xs.length`')


def test_an_explicit_panic_keeps_the_error(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let b = [1 2 3]\n    printl(loud(b))', 'it can reach a `panic` in its module')


def test_a_panic_through_another_call_keeps_the_error(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let b = [1 2 3]\n    printl(via(b))', 'calling `via`')


def test_a_length_changed_before_the_index_keeps_the_error(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let b:array<int64> = [1]\n    if b.length >? 0 {printl(popper(@b))}', 'calling `popper`')


def test_a_cleared_call_leaves_its_caller_free_of_panics(compiler, tmp_path):
    (tmp_path / 'b.dewy').write_text('$runtime_checks\nhead = (p:array<int64>):>int64 => p[0]\n')
    (tmp_path / 'a.dewy').write_text('from p"b.dewy" import (head)\n'
                                     'safe_head = (xs:array<int64>):>int64 => if xs.length >? 0 head(xs) else 0\n')
    main = tmp_path / 'main.dewy'
    main.write_text('from p"a.dewy" import (safe_head)\n'
                    'f = (xs:array<int64>):>int64 & no panics => safe_head(xs)\n'
                    'main = () => {\n    let e:array<int64> = []\n    printl(f([7 8]) safe_head(e))\n}\n')
    result = subprocess.run([compiler, main], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0 and result.stdout.split() == ['7', '0'], result.stderr


def test_a_call_left_uncleared_beside_a_cleared_one_is_still_reported(compiler, tmp_path):
    rejected(compiler, tmp_path, '    let buf = [1 2 3]\n    let e:array<int64> = []\n'
             '    if buf.length >? 0 {printl(head(buf))}\n    printl(head(e))', 'main.dewy:6:12: error: calling `head` may panic')
