"""facts_preconds and facts_lifecycle limit group evidence to the sole callback use."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps21/groups.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_changed_groups(compiler, tmp_path, write):
    src = mutation(SOURCE, 'parts', 'array<string>', '[]', write)
    rejected(compiler, tmp_path, src, 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('([a-z])', '[a-z]'),
    ('(a)', 'a'),
    ('parts[0]', 'parts[1]'),
    ('regex("(a)")', '(match regex(suffix) { r:Regex => r _e:RegexError => letters })'),
    ('# extra', 'printl(text.replace(regex("z") @put))'),
    ('# extra', 'let alias = @put; printl(text.replace(regex("z") @alias))'),
    ('# extra', 'let f = ($capture put) => "z".replace(regex("z") @put); printl(f())'),
    ('# extra', 'printl(put(Match(0 1 "a" [])))'),
    ('# write', 'printl(upper(Match(0 1 "a" [])))'),
    ('printl("a!', 'printl("z".replace(regex("z") @upper))\nprintl("a!'),
    ('const letters', 'let letters'),
])
def test_unknown_callback_input(compiler, tmp_path, old, new):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'in bounds')
