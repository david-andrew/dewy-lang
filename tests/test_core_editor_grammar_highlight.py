"""Highlighting decisions carried over from udewy's grammar: declarations, word operators, calls, types."""
import pytest

from tests.test_core_editor_grammar import grammar, scope_of  # noqa: F401


@pytest.mark.parametrize(('line', 'text', 'scope'), [
    # a top-level function declaration keeps its `let`
    ('let p1 = (grid:array<0|1> size:int) => {', 'let', 'keyword.declaration'),
    ('let p1 = (grid:array<0|1> size:int) => {', 'p1', 'entity.name.function'),
    ('const main = ():>void => {', 'const', 'keyword.declaration'),
    ('let Point:type = [x:float64 y:float64]', 'let', 'keyword.declaration'),
    ('    let cells:array<0|1> = fill(0 n)', 'let', 'keyword.declaration'),
    # word operators are keywords, apart from symbolic operators
    ('loop r + k <? size and c + k <? size {', 'and', 'keyword.other.word-operator'),
    ('loop r + k <? size and c + k <? size {', '<?', 'keyword.operator.comparison'),
    ('loop r + k <? size and c + k <? size {', '+', 'keyword.operator.arithmetic'),
    ('loop r in [0..size) {', 'in', 'keyword.other.word-operator'),
    ('ok = a or not b', 'or', 'keyword.other.word-operator'),
    ('ok = a or not b', 'not', 'keyword.other.word-operator'),
    ('x is? T', 'is?', 'keyword.other.word-operator.comparison'),
    ('x isnt? none', 'isnt?', 'keyword.other.word-operator.comparison'),
    ('x in? xs', 'in?', 'keyword.other.word-operator.comparison'),
    ('i not=? 0', 'not=?', 'keyword.other.word-operator.comparison'),
    ('i not<? 0', 'not<?', 'keyword.other.word-operator.comparison'),
    ('n = x as int64', 'as', 'keyword.other.word-operator'),
    ('E:type = type of error', 'of', 'keyword.other.word-operator'),
    # => is an operator
    ('f = () => 1', '=>', 'keyword.operator.arrow'),
    # a name against a string is a call
    ('printl"p1={count}"', 'printl', 'entity.name.function.call'),
    ("lines = p'input'.read_text", 'p', 'entity.name.function.call'),
    ('path = r"C:\\x"', 'r', 'storage.type.string.raw'),
    # interpolation is code inside the string
    ('printl"p1={count}"', '{', 'punctuation.definition.template-expression.begin'),
    ('printl"p1={count}"', 'count', 'meta.embedded.line'),
    ('printl"p1={count}"', 'count', 'variable.other.readwrite'),
    ('printl"{if a {1} else {2}} done"', ' done', 'string.quoted.double'),
    # escapes: \x is not one
    ('s = "a\\x41"', '\\x', 'invalid.illegal.escape'),
    ('s = "a\\n"', '\\n', 'constant.character.escape'),
    ('s = "a\\""', '\\"', 'constant.character.escape'),
    # metatags: $ is punctuation, the name a keyword
    ('$runtime_assert n >? 0', '$', 'punctuation.definition.directive'),
    ('$runtime_assert n >? 0', 'runtime_assert', 'keyword.other.directive'),
    # number prefixes apart from the digits
    ('mask = 0xFF00', '0x', 'storage.type.numeric.prefix'),
    ('mask = 0xFF00', 'FF00', 'constant.numeric.integer.based'),
    # plain names, and the annotated type
    ('count = 0', 'count', 'variable.other.readwrite'),
    ('step = (dt:seconds):>meters => 0', 'seconds', 'entity.name.type'),
    ('step = (dt:seconds):>meters => 0', 'meters', 'entity.name.type'),
    ('step = (dt:seconds):>meters => 0', 'dt', 'variable.other.readwrite'),
    ('size:int64 = 3', 'int64', 'support.type.builtin'),
    ('last = xs[end]', 'end', 'constant.language'),
])
def test_carried_scopes(grammar, line, text, scope):  # noqa: F811
    scopes = scope_of(grammar, line, text)
    assert any(s.startswith(scope) for s in scopes), (text, scopes)


def test_word_operators_are_not_symbol_operators(grammar):  # noqa: F811
    for word in ('and', 'or', 'xor', 'nand', 'nor', 'xnor', 'not', 'in', 'of', 'as', 'transmute'):
        scopes = scope_of(grammar, f'x = a {word} b', word)
        assert not any(s.startswith('keyword.operator') for s in scopes), (word, scopes)


def test_interpolation_braces_nest(grammar):  # noqa: F811
    lines, stack = grammar.tokenize('s = "{[x=1].x} and {f({a})}"\nlet after = 1')
    assert stack == []
    assert any('keyword.declaration.dewy' in s for t, s in lines[1] if t == 'let')
