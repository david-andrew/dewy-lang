"""compiler/lsp_symbols.dewy: the editor's symbol table holds exactly characters a name may hold: the original character set
(decisions.md, "Identifier characters are the original set"), and the lexer takes each of them."""
import subprocess

import pytest

from tests.test_core_editor_features import Client, compiler_path

GREEK = 'ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩαβγδεϵζηθικλμνξοπρςστυφχψω'
LETTERS = GREEK + 'ℂℕℤℚℝℙℍ𝔼𝕊𝕋𝔽𝔾ℵℒ' + '‾°µ'
SUBSCRIPTS = '₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₒₓₕₖₗₘₙₚₛₜᵢᵣᵤᵥⱼᵦᵧᵨᵩᵪ'
SUPERSCRIPTS = '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᴬᴭᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴻᴼᴾᴿᵀᵁᵂᵃᵅᵆᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᵝᵞᵟᵠᵡᶿꜝ'
DECORATIONS = SUBSCRIPTS + SUPERSCRIPTS + '℠™©®' + '′″‴⁗' + '!'


@pytest.fixture(scope='module')
def table(tmp_path_factory):
    directory = tmp_path_factory.mktemp('symbols')
    compiler = compiler_path()
    client = Client(compiler, directory)
    try:
        yield compiler, client.request('dewy/symbols', {})
    finally:
        client.close()


def test_every_symbol_is_a_name_character(table):
    _, entries = table
    for entry in entries:
        for ch in entry['symbol']:
            assert ch in LETTERS or ch in DECORATIONS, (entry['name'], hex(ord(ch)))


def test_the_dropped_symbols_are_gone(table):
    _, entries = table
    symbols = {entry['symbol'] for entry in entries}
    for gone in 'ℓℏħ∂∇ϑϕ̂̃̄̇̈':
        assert gone not in symbols, hex(ord(gone))
    assert {'hat', 'bar', 'dot', 'ddot', 'tilde', 'ell', 'hbar', 'partial', 'nabla'} \
        .isdisjoint(entry['name'] for entry in entries)


def test_the_added_symbols_are_there(table):
    _, entries = table
    symbols = {entry['symbol'] for entry in entries}
    for wanted in 'ℂℕℤℚℝℙℍ𝔼𝕊𝕋𝔽𝔾ℵℒ‾′″‴⁗ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᴬᴮᴰᴱᴳᴴᴵᴶᴷᴸᴹᴺᴼᴾᴿᵀᵁᵂ°φ':
        assert wanted in symbols, wanted
    by_name = {entry['name']: entry['symbol'] for entry in entries}
    assert by_name['bbR'] == 'ℝ' and by_name['aleph'] == 'ℵ' and by_name['scrL'] == 'ℒ'
    assert by_name['dprime'] == '″' and by_name['^n'] == 'ⁿ' and by_name['overline'] == '‾'
    assert by_name['bang'] == '!'


def test_the_lexer_takes_every_symbol(table, tmp_path):
    compiler, entries = table
    lines = ['main = () => {']
    for number, entry in enumerate(entries):
        symbol = entry['symbol']
        # (a decoration follows a letter; every other symbol also starts a name)
        name = f'x{number}{symbol}' if symbol in DECORATIONS else f'{symbol}{number}'
        lines.append(f'    let {name} = {number}')
    lines.append('}')
    path = tmp_path / 'symbols.dewy'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    done = subprocess.run([str(compiler), 'check', str(path)], capture_output=True, text=True)
    assert 'not a name character' not in done.stderr + done.stdout, done.stderr + done.stdout
    assert 'decorates a name' not in done.stderr + done.stdout, done.stderr + done.stdout
