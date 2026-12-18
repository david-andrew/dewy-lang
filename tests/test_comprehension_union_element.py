"""A comprehension into `array<[int int]> | E` or `array<[int int]>?` builds tuples
(compiler/checks_value_hooks.dewy): the elements take the array member's element type,
as an array literal's do, instead of becoming arrays of arrays."""
import subprocess

from tests.support import compiler

SOURCE = '''E:type = type of error & [message:string]
g = (xs:array<int>):>array<[int int]> | E => [loop i in 0.. and d in xs [d i]]
main = () => {
    printl(g([5 6]) or_throw)
    let r:array<[int int]>? = [loop i in 0..1 [i i]]
    printl(r)
    let s:array<[int string]> | int = [loop i in 0..1 [i "a"]]
    printl(s)
}
'''


def test_comprehension_into_union_keeps_tuple_elements(compiler, tmp_path):
    path = tmp_path / 'tuples.dewy'
    path.write_text(SOURCE)
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout == '[[5 0] [6 1]]\n[[0 0] [1 1]]\n[[0 "a"] [1 "a"]]\n', ran.stdout
