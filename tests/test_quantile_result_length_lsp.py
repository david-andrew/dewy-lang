"""quantile(xs qs) has one value per probability: indexing proves from qs, and the editor says so."""
# Covers compiler/facts_library.dewy, compiler/facts_capture.dewy,
# compiler/facts_slice_prep.dewy.
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_quantile_array_result_length(client, tmp_path):
    ok_source = (
        'main = ():>void => {\n'
        '    let xs:array<float64> = [3.0 1.0 2.0 4.0]\n'
        '    let qs:array<float64> = [0.25 0.75]\n'
        '    let got = quantile(xs qs)\n'
        '    printl"{got[0]} {got[1]}"\n'
        '}\n'
    )
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found

    bad_source = (
        'main = ():>void => {\n'
        '    let xs:array<float64> = [3.0 1.0 2.0 4.0]\n'
        '    let qs:array<float64> = [loop a in args 0.5]\n'
        '    let got = quantile(xs qs)\n'
        '    printl"{got[0]}"\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_source, name='bad.dewy', later=True)
    assert any('cannot prove index is in bounds: `got[0]` needs `got.length >? 0`' in m for m in found), found
