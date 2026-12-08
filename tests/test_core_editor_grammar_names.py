"""The TextMate grammar colours every Dewy name, including the non-ASCII name characters (LANGUAGE.md, names)."""
import json

from tests.test_core_editor_grammar import GRAMMAR, Grammar


def test_unicode_names_are_one_identifier():
    grammar = Grammar(json.loads(GRAMMAR.read_text(encoding='utf-8')))
    for name in ['i₀', 'xᵢ', 'Δt₀′', 'n!', 'ϵ', 'ℝ', 'x²', 'θ_max', '°C', 'µs']:
        line = f'{name} = 1'
        (tokens,), _ = grammar.tokenize(line)
        first_text, first_scopes = tokens[0]
        assert first_text == name, (name, tokens)
        assert any('variable' in s or 'entity' in s for s in first_scopes), (name, first_scopes)


def test_ascii_names_unchanged_and_operators_not_names():
    grammar = Grammar(json.loads(GRAMMAR.read_text(encoding='utf-8')))
    (tokens,), _ = grammar.tokenize('total = count + 1')
    assert tokens[0][0] == 'total'
    (tokens,), _ = grammar.tokenize('x ≤ y')
    assert not any(t == 'x ≤' for t, _ in tokens)
