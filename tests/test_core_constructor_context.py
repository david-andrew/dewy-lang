"""checker_expr defers generic constructors through checker_call_queries.

checker_call_convert scores their fields. aggregate_sources and
struct_construction apply the same nominal choice to the winning argument.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

TERM = 'Term:type = <T>[col:int value:T]\n'


@pytest.mark.parametrize('source', [
    'show = (x:Term<float64> | none) => printl(x)\nshow(Term[1 0.5])',
    'show = (x:Term<float64> | string) => printl(x)\nshow(Term[1 0.5])',
    'show = (x:Term<rational> | Term<float64>) => printl(x)\nshow(Term[1 0.5])',
    'show = <T>(x:T) => printl(x)\nshow(Term[1 0.5])',
    'show = <T>(x:array<Term<T>>) => printl(x)\nshow([Term[1 0.5]])',
    'show = <T>(x:iterable<Term<T>>) => { loop v in x printl(v) }\nshow([Term[1 0.5]])',
    'show = <T>(x:Term<T> y:T) => printl(x.value+y)\nshow(Term[1 0.5] float64(2.0))',
    'Wrap:type = <T>[item:T]\nshow = (x:Wrap<Term<float64>>) => printl(x)\nshow(Wrap[Term[1 0.5]])',
    'show = (x:array<Term<string>>) => printl(x)\nshow = (x:array<Term<float64>>) => printl(x)\n'
    'show([Term[1 0.5]])\nshow([Term[1 "one"]])',
    'show = (x:Term<string>) => printl(x)\nshow = (x:Term<float64>) => printl(x)\n'
    'show(Term[value=0.5 col=1])\nshow(Term[2 "two"])',
    'show = (x:Term<float64>) => printl(x)\nlet a = [Term<float64>[0 0.5]]\nshow(a[0])',
])
def test_constructor_target(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(TERM + source + '\n')
    subprocess.run([compiler, 'check', path], check=True, timeout=patience(30))


@pytest.mark.parametrize('target,argument', [
    ('Other<float64>', 'Term[1 0.5]'),
    ('Term<float64>', 'Term[1 "hi"]'),
    ('Term<float64>', 'Term[value="hi" col=1]'),
    ('Term<float64>', 'Term["bad" 0.5]'),
    ('Term<rational>', 'Term[1 float64(0.5)]'),
    ('Term<float64>', 'Term<rational>[1 0.5]'),
    ('Term<float64>', 'already'),
    ('array<Term<float64>>', '[Term[1 0.5] Term[2 "bad"]]'),
])
def test_constructor_does_not_retype_values(compiler, tmp_path, target, argument):
    rejected(compiler, tmp_path, TERM + f'''Other:type = <T>[col:int value:T]
show = (x:{target}) => printl(x)
let already = Term[1 0.5]
show({argument})
''', 'expects ' + target)
