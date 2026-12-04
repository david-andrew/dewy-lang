"""Tests for compiler/packed_bits.dewy and packed bit-array edge cases."""
import subprocess

import pytest

from tests.support import compiler


@pytest.mark.core_quick
def test_packed_bits_shaped_transmute_word_count_panic(compiler, tmp_path):  # noqa: F811
    """Shaped packed transmute panics cleanly when word count mismatches row-aligned shape."""
    src = tmp_path / 'bad_words.dewy'
    src.write_text('''$runtime_checks
main = () => {
    let raw:array<uint8> = [uint8(0) uint8(0) uint8(0) uint8(0) uint8(0)]
    let img = raw transmute array<bool length=[3 10] packed=uint8 bit_order='msb_first'>
    printl(img.length)
}
''')
    out = tmp_path / 'bad_words'
    built = subprocess.run([compiler, 'build', src, '-o', out], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([out], capture_output=True, text=True)
    assert ran.returncode != 0
    assert 'transmute expected 6 words' in ran.stderr, ran.stderr


@pytest.mark.core_quick
def test_packed_bits_explicit_copies_nd_repack_rejected(compiler, tmp_path):  # noqa: F811
    """Repacking an N-D array between storages is rejected under $explicit_copies."""
    src = tmp_path / 'nd_repack.dewy'
    src.write_text('''$explicit_copies
$runtime_checks
main = () => {
    let img:array<bool length=[3 10] packed=uint8> = fill(false 3 10)
    let plain:array<bool length=[3 10]> = img
    printl(plain.length)
}
''')
    checked = subprocess.run([compiler, 'check', src], capture_output=True, text=True)
    assert checked.returncode != 0
    assert 'changing packed array storage copies and repacks' in checked.stderr, checked.stderr
