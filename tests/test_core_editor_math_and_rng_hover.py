"""Math builtins, Dewy string predicate spellings, and Rng hover stay clean of internal names."""
# Covers compiler/ide_text.dewy, compiler/lsp_requests.dewy, compiler/lsp_text.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''from units import rad

step = (@r:Rng x:float64):>float64 => {
    let s = "hello"
    if s.startswith("h") and s.endswith("o") {
        return sqrt(x) + sin(x * rad) + r.next_float
    }
    0.0
}

main = ():>void => {
    let r = rng(1)
    printl(step(@r 4.0))
}
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        assert not [d for d in diags if d['severity'] == 1], diags
        yield client, path
    finally:
        client.close()


def at(path, needle, offset=0):
    return {'textDocument': {'uri': path.as_uri()}, 'position': position(SOURCE, needle, offset)}


def test_rng_math_builtins_and_startswith_spellings(session):
    client, path = session
    # `Rng` hover never leaks `__wrap64`.
    h_rng = client.request('textDocument/hover', at(path, 'Rng', 1))['contents']['value']
    assert '__wrap64' not in h_rng, h_rng
    assert "uint64<overflow='wrap'>" in h_rng, h_rng

    # `startswith` / `endswith` hover uses Dewy's spelling, not Jo's `starts_with` / `ends_with`.
    h_sw = client.request('textDocument/hover', at(path, 'startswith', 2))['contents']['value']
    assert 'startswith=(' in h_sw and 'starts_with=' not in h_sw, h_sw
    h_ew = client.request('textDocument/hover', at(path, 'endswith', 2))['contents']['value']
    assert 'endswith=(' in h_ew and 'ends_with=' not in h_ew, h_ew

    # `sqrt` and `sin` (including unit-bearing `sin(x * rad)`) provide signature help and hover docs.
    h_sqrt = client.request('textDocument/hover', at(path, 'sqrt(x)', 1))['contents']['value']
    assert 'sqrt=(x:float64):>float64' in h_sqrt and 'Square root' in h_sqrt, h_sqrt
    s_sqrt = client.request('textDocument/signatureHelp', at(path, 'sqrt(x)', len('sqrt(')))
    assert s_sqrt and s_sqrt['signatures'][0]['label'] == 'sqrt=(x:float64):>float64', s_sqrt
    s_sin = client.request('textDocument/signatureHelp', at(path, 'sin(x * rad)', len('sin(')))
    assert s_sin and s_sin['signatures'][0]['label'].startswith('sin=('), s_sin
