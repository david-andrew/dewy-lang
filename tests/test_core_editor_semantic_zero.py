"""Semantic tokens never include zero-length tokens (a `$runtime_assert` lowers to a call with no source text)."""
from tests.test_core_editor_features import Client, compiler_path


def test_runtime_assert_sends_no_zero_length_tokens(tmp_path):
    source = tmp_path / 'main.dewy'
    text = '''main=():>void=>{
    let xs:array<int64>=[1 2 3]
    $runtime_assert xs.length >=? 3, "need three"
    printl(xs[2])
}
'''
    source.write_text(text)
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(source.as_uri(), text, 1)
        data = client.request('textDocument/semanticTokens/full', {'textDocument': {'uri': source.as_uri()}})['data']
        lengths = [data[i + 2] for i in range(0, len(data), 5)]
        assert data and all(length > 0 for length in lengths), data
    finally:
        client.close()
