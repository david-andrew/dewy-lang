"""facts_capture and facts_preconds: a signed fixed-width `a // b` asks its callers for its
divisor, as `a % b` does, and for a dividend above the type's minimum (`t.min // -1`
overflows), worded `a >? int64.min`, so neither is reported inside the helper. The lift names a
formal only: a dividend the helper changes first is never lifted, whichever way it is written."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


def check(compiler, tmp_path, name, source):  # noqa: F811
    program = tmp_path / f'{name}.dewy'
    program.write_text(source)
    return subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))


@pytest.mark.parametrize('op', ['//', '%'])
@pytest.mark.parametrize('width', ['int64', 'int32', 'int'])
def test_quotient_and_remainder_report_the_divisor_at_the_call(compiler, tmp_path, width, op):  # noqa: F811
    source = (f'f = (a:{width} b:{width}):>{width} => a {op} b\n'
              f'main = () => {{\n    let n = {width}(args.length % 3) - {width}(1)\n    printl(f({width}(7) n))\n}}\n')
    result = check(compiler, tmp_path, 'call', source)
    assert result.returncode != 0
    assert ':4:12: error: cannot prove precondition `b not=? 0` for call to `f`' in result.stderr, result.stderr
    assert 'note: `f` requires `b not=? 0` on line 1' in result.stderr
    assert 'cannot prove divisor is nonzero' not in result.stderr and 'fits in' not in result.stderr


def test_a_minimum_dividend_is_the_callers_to_rule_out(compiler, tmp_path):  # noqa: F811
    source = ('f = (a:int64 b:int64):>int64 => a // b\n'
              'g = (a:int64 b:int64):>int64 => a % b\n'
              'main = () => {\n    printl(g(int64.min -1))\n    printl(f(int64.min 2))\n}\n')
    result = check(compiler, tmp_path, 'minimum', source)
    assert result.returncode != 0
    assert ':5:12: error: cannot prove precondition `a >? int64.min` for call to `f`' in result.stderr, result.stderr
    # (a remainder by -1 is 0: nothing to ask)
    assert ':4:' not in result.stderr


WRITES = {
    'direct': 'let x = a\n    x = int64.min',
    'helper': 'let x = a\n    set(@x int64.min)',
    'later argument': 'let x = a\n    set_after(x @x int64.min)',
    'closure': 'let x = a\n    let c = ($capture @x):>void => { x = int64.min }\n    c()',
    'function value': 'let x = a\n    call(($capture @x):>void => { x = int64.min })',
    'unpacking': 'let x = a\n    let y:int64 = 0\n    [x y] = [int64.min x]',
    'copy between writes': 'let x = a\n    x = x\n    let y = x\n    x = int64.min',
    'place loop': 'let xs = [a]\n    loop @e in xs { e = int64.min }\n    let x = xs[0]',
    'global': 'let r = bump()\n    let x = gl',
}
DECLS = ('set = (@n:int64 v:int64):>void => { n = v }\n'
         'set_after = (u:int64 @n:int64 v:int64):>void => { n = v }\n'
         'call = (g:(():>void)):>void => { g() }\n'
         'let gl:int64 = 7\nbump = ():>int64 => { gl = int64.min; 0 }\n')


@pytest.mark.parametrize('style', sorted(WRITES))
def test_a_dividend_changed_before_the_division_is_not_lifted(compiler, tmp_path, style):  # noqa: F811
    body = WRITES[style]
    source = DECLS + f'f = (a:int64 b:int64):>int64 => {{\n    {body}\n    x // b\n}}\nmain = () => printl(f(7 2))\n'
    result = check(compiler, tmp_path, 'changed', source)
    assert result.returncode != 0, (style, source)


@pytest.mark.parametrize('style', ['loop', 'defer'])
def test_a_dividend_changed_after_a_pass_is_not_lifted(compiler, tmp_path, style):  # noqa: F811
    write = 'defer { x = int64.min }\n        s += x // b' if style == 'defer' else 's += x // b\n        x = int64.min'
    source = (f'f = (a:int64 b:int64):>int64 => {{\n    let x = a\n    let s:int64 = 0\n'
              f'    loop _ in [0..2) {{\n        {write}\n    }}\n    s\n}}\nmain = () => printl(f(7 2))\n')
    assert check(compiler, tmp_path, 'passes', source).returncode != 0, source


def test_callers_that_rule_both_out_build_and_run_in_the_checked_build(compiler, tmp_path):  # noqa: F811
    source = ('f = (a:int64 b:int64):>int64 => a // b\n'
              'main = () => {\n    printl(f(int64.max -1))\n    printl(f(-7 2))\n}\n')
    program = tmp_path / 'ok.dewy'
    program.write_text(source)
    binary = tmp_path / 'ok'
    subprocess.run([compiler, '--internal-proof-check', 'build', program, '-o', binary], capture_output=True,
                   check=True, timeout=patience(120))
    run = subprocess.run([binary], capture_output=True, timeout=patience(15))
    assert (run.returncode, run.stdout) == (0, b'-9223372036854775807\n-4\n'), run.stderr


def test_hover_shows_both_inferred_requirements(compiler, tmp_path):  # noqa: F811
    text = 'f = (a:int64 b:int64):>int64 => a // b\nmain = () => printl(f(7 2))\n'
    program = tmp_path / 'hover.dewy'
    program.write_text(text)
    uri = program.as_uri()
    client = Client(compiler, tmp_path)
    try:
        diagnostics = client.set_text(uri, text, 1)
        assert not [d for d in diagnostics if d['severity'] == 1], diagnostics
        import time
        time.sleep(0.7)
        hover = client.request('textDocument/hover', {'textDocument': {'uri': uri}, 'position': {'line': 0, 'character': 0}})
    finally:
        client.close()
    value = str(hover['contents']['value']) if hover else ''
    assert 'requires' in value and 'b not=? 0' in value and 'a >? int64.min' in value, value
