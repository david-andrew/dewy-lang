"""A recursive function with an inferred result whose finished body widens what its recursive
call was read as (compiler/checks_stmt_hooks.dewy, recorded in compiler/checker_bodies.dewy).

The recursive call is checked against the result the base cases give (`int`, `Net`); a later
`or_throw` adds failures (`int | E`, `Bad | Net`), and the call compiled for the narrower result
gave a wrong value or crashed. It is now an error naming the result to write, and writing it runs.
"""
import subprocess

import pytest

from tests.support import compiler

DOWN = '''E:type = type of error & [message:string]
down = (n:int){result} => {{
    if n <? 0 {{return E["neg"]}}
    if n =? 0 {{return 0}}
    down(n - 1) or_throw
}}
main = () => {{
    let r = down(3)
    printl(r ?? -1)
}}
'''
NET = '''Net:type = [address:int prefix:int]
Bad:type = type of error & [message:string]
g = (mask:int):>int | Bad => mask + 1
parse = (text:string){result} => {{
    if text.length >? 3 {{
        let p = g((parse("ab") or_throw).address) or_throw
        return Net[address=p prefix=1]
    }}
    Net[address=4294963200 prefix=32]
}}
main = ():>void => {{
    match parse("abcd") {{ n:Net => printl(n.address)  _ => printl"err" }}
}}
'''


@pytest.mark.parametrize('source, name, read, settled, out', [
    (DOWN, 'down', 'int', 'int | E', '0\n'),
    (NET, 'parse', 'Net', 'Bad | Net', '4294963201\n'),
])
def test_widened_recursive_result_asks_for_it(compiler, tmp_path, source, name, read, settled, out):
    path = tmp_path / 'r.dewy'
    path.write_text(source.format(result=''))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert (f"error: recursive function '{name}' needs its result type written: this call was read as {read} "
            f"before the rest of its body made the result {settled}; write it, `{name} = (...):>{settled} => ...`") in result.stderr, result.stderr
    path.write_text(source.format(result=f':>{settled}'))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == out, ran.stdout + ran.stderr


def test_recursive_inferred_result_that_settles_as_read_runs(compiler, tmp_path):
    path = tmp_path / 'fib.dewy'
    path.write_text('fib = (n:int) => {\n    if n <? 2 {return n}\n    fib(n - 1) + fib(n - 2)\n}\nmain = () => printl(fib(10))\n')
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '55\n', ran.stdout + ran.stderr
