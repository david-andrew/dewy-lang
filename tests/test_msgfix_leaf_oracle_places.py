"""The leaf oracle records a library place the same whether a note names it by path or as `lib/...`."""
# Covers tests/leaf_oracle.py.
from tests.leaf_oracle import wordless


def test_library_note_places_record_alike():
    absolute = '<root>/lib/prelude/numbers.dewy:8:25: note: the contract is declared here\n    mod = x\n'
    relative = 'lib/prelude/numbers.dewy:8:25: note: the contract is declared here\n    mod = x\n'
    assert wordless(absolute) == wordless(relative) == '<root>/lib/prelude/numbers.dewy: note\n    mod = x\n'


def test_program_places_keep_their_lines():
    text = '<tmp>/main.dewy:3:5: error: nope\n    x\n'
    assert wordless(text) == '<tmp>/main.dewy:3:5: error\n    x\n'
