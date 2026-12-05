"""Token scopes in the dictionary-counting script and related language forms."""
import pytest

from tests.test_core_editor_grammar import grammar  # noqa: F401


@pytest.mark.parametrize(('source', 'scoped'), [
    ('x ?? continue', {'??': 'keyword.operator.coalesce', 'continue': 'keyword.control'}),
    ('loop {k v} in d {}', {'{': 'punctuation.section.group.begin', 'in': 'keyword.other.word-operator'}),
    ('loop (k v) in d {}', {'(': 'punctuation.section.group.begin', ')': 'punctuation.section.group.end'}),
    ('x is? T and x in? xs', {'is?': 'keyword.other.word-operator.comparison', 'in?': 'keyword.other.word-operator.comparison'}),
    ('i not=? 0 and i <? 5', {'not=?': 'keyword.other.word-operator.comparison', '<?': 'keyword.operator.comparison'}),
    ('p"counts"\n    .read_text\n    .trim or_throw', {
        'p': 'entity.name.function.call', 'counts': 'string.quoted.double',
        'read_text': 'variable.other.member', 'trim': 'variable.other.member', 'or_throw': 'keyword.control'}),
    ("fmt'03'(n)", {'fmt': 'entity.name.function.call', '03': 'string.quoted.single'}),
    ('error"bad" & [code=1]', {'error': 'entity.name.function.call', 'bad': 'string.quoted.double',
                               '&': 'keyword.operator.type', '[': 'punctuation.section.group.begin'}),
    ('T:type = A & B', {'&': 'keyword.operator.type'}),
    ('[0..20ms)', {'20': 'constant.numeric.decimal', 'ms': 'keyword.other.unit'}),
    ('0deg 0g 90° 0b101', {'deg': 'keyword.other.unit', 'g': 'keyword.other.unit', '°': 'keyword.other.unit',
                            '0b': 'storage.type.numeric.prefix', '101': 'constant.numeric.integer.based'}),
    ('$runtime_checks $unsafe $program.max_cores $outer', {
        'runtime_checks': 'keyword.other.directive', 'unsafe': 'keyword.other.directive',
        'program.max_cores': 'keyword.other.directive', 'outer': 'entity.name.label'}),
    ('lazy loop x in xs { defer f() }', {'lazy': 'keyword.control', 'defer': 'keyword.control'}),
])
def test_script_scopes(grammar, source, scoped):  # noqa: F811
    lines, stack = grammar.tokenize(source)
    assert not stack
    for text, scope in scoped.items():
        assert any(token == text and scope + '.dewy' in scopes
                   for line in lines for token, scopes in line), (text, lines)
