"""Zip-loop counters count in machine words (A1), and int_cost_notes.dewy explains `int` storage costs (D).

A1: `loop i in [0..xs.length) and x in xs` counts in the range's element type,
as the same range alone does, and partners index by that counter; the hidden
position of `loop a in xs and b in ys` is a word. D: when `$no_hidden_costs`
rejects an allocation that an `int` binding causes, the notes name the binding,
why it is `int`, and the fixes.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tools.compiler.speed import Counter
from tests.waiting import patience


def _kernel(loop: str, params: str = 'xs:array<int64>', args: str = 'xs') -> str:
    return f'''work = ({params}):>int64<overflow='wrap'> => {{
    let s:int64<overflow='wrap'> = 0
{loop}
    s
}}
main = ():>void => {{
    let xs = fill(int64(3) 1000)
    let ys = fill(int64(4) 1000)
    let t:int64<overflow='wrap'> = 0
    loop r in [0..20000) {{ t += work({args}) }}
    printl"{{t}}"
}}
'''


PLAIN = _kernel('''    loop i in [0..xs.length) {
        s += xs[i] + i
    }''')
# The plain loop doing the zip's work: it also tests the partner's length.
PLAIN_TESTED = _kernel('''    let ss = xs
    loop i in [0..xs.length) {
        if i >=? ss.length {break}
        s += ss[i] + i
    }''')
ZIP = _kernel('''    loop i in [0..xs.length) and x in xs {
        s += x + i
    }''')
ZIP_OPEN = _kernel('''    loop i in 0.. and x in xs {
        s += x + i
    }''')
ZIP_PAIR = _kernel('''    loop a in xs and b in ys {
        s += a + b
    }''', 'xs:array<int64> ys:array<int64>', 'xs ys')


def _build(compiler, tmp_path, name, source, *flags):
    src = tmp_path / f'{name}.dewy'
    src.write_text(source)
    out = tmp_path / name
    res = subprocess.run([compiler, 'build', '--release', *flags, src, '-o', out], capture_output=True, text=True, timeout=patience(120))
    assert res.returncode == 0, res.stdout + res.stderr
    return out, res.stdout


@pytest.mark.core_quick
def test_zip_counters_have_no_bigint_ir(compiler, tmp_path):
    for name, source in (('zip', ZIP), ('zip_open', ZIP_OPEN), ('zip_pair', ZIP_PAIR)):
        src = tmp_path / f'{name}.dewy'
        src.write_text(source)
        res = subprocess.run([compiler, 'build', '--release', '--ir', src], capture_output=True, text=True, timeout=patience(120))
        assert res.returncode == 0, res.stdout + res.stderr
        for helper in ('__mi_word', '__mi_words', '__mi_compare', '__mi_add', '__mi_sub', '__mi_signed'):
            assert f'fn f_{helper}_' not in res.stdout, f'{name}: unexpected bigint helper {helper} in release IR'


def test_zip_loop_instructions_match_plain_loop(compiler, tmp_path):
    try:
        counter = Counter('auto')
    except RuntimeError as error:
        pytest.skip(str(error))
    counts = {}
    for name, source in (('plain', PLAIN), ('plain_tested', PLAIN_TESTED), ('zip', ZIP), ('zip_open', ZIP_OPEN)):
        binary, _ = _build(compiler, tmp_path, name, source)
        counts[name] = counter.count([binary], {})
    # Before A1 the zip loop ran 13.5x the plain loop (int counters). Now it is
    # the plain loop plus the partner's own length test.
    assert counts['zip'] <= counts['plain_tested'] * 1.02, counts
    assert counts['zip_open'] <= counts['plain'] * 1.02, counts
    assert counts['zip'] <= counts['plain'] * 1.5, counts


def _diagnostics(compiler, tmp_path, source):
    src = tmp_path / 'costs.dewy'
    src.write_text(source)
    res = subprocess.run([compiler, 'build', src, '-o', tmp_path / 'costs'], capture_output=True, text=True, timeout=patience(120))
    assert res.returncode != 0
    return res.stdout + res.stderr


def test_int_cost_notes_name_the_binding(compiler, tmp_path):
    text = _diagnostics(compiler, tmp_path, '''$no_hidden_costs
best = (xs:array<int64>):>int => {
    let m = 0
    loop x in xs {if x >? 0 {m = m * 3 - x}}
    m
}
main = () => {
    $no_hidden_costs=false
    printl"{best([1 2])}"
}
''')
    assert "`m` is `int` (arbitrary precision)" in text, text
    assert "`m` is given values with no common bound (`m = ...` in a loop)" in text, text
    assert 'help: keep `m` in a machine word' in text, text


def test_int_cost_notes_skip_other_allocations(compiler, tmp_path):
    text = _diagnostics(compiler, tmp_path, '''$no_hidden_costs
greet = (name:string):>string => "hi {name}"
main = () => {
    $no_hidden_costs=false
    printl(greet("x"))
}
''')
    assert 'allocation' in text, text
    assert 'is `int` (arbitrary precision)' not in text, text
