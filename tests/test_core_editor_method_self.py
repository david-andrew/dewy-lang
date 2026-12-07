"""Record methods never leak `$self` in hover, signature help, or completion."""
# Covers compiler/ide_decls.dewy, compiler/ide_index.dewy, compiler/lsp_forms.dewy,
# compiler/lsp_requests.dewy, compiler/lsp_text.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''Box:type = <T>[
    items:array<T> = []

    # Store value at slot.
    put = (slot:int64 value:T):>void => {
        if slot >=? 0 and slot <? items.length {
            items[slot] = value
        } else {
            push_pair(slot value)
        }
    }

    push_pair = (slot:int64 value:T):>void => {
        let _ = slot
        items.push(value)
    }
]

main = ():>void => {
    let b = Box<int64>[]
    b.put(0 42)
    let xs = [3 1 2]
    let ys = xs.sorted(reverse=true)
    printl(ys.length)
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


def at(path, text, needle, offset=0, nth=0):
    return {'textDocument': {'uri': path.as_uri()}, 'position': position(text, needle, offset, nth)}


def test_method_hover_and_signature_help_hide_self(session):
    client, path = session
    # Hover on dot-call method shows receiver type before dot, never `$self`.
    hover = client.request('textDocument/hover', at(path, SOURCE, 'b.put(0 42)', 2))
    text = hover['contents']['value']
    assert '$self' not in text, text
    assert 'Box<int64>.put=(slot:int64 value:int64):>void' in text, text
    assert 'Store value at slot.' in text, text

    # Hover on intra-method call also hides `$self`.
    hover2 = client.request('textDocument/hover', at(path, SOURCE, 'push_pair(slot value)', 2))
    text2 = hover2['contents']['value']
    assert '$self' not in text2, text2
    assert 'push_pair=(slot:int64 value:int64):>void' in text2, text2

    # Signature help on dot-call: arg 0 is `slot`, arg 1 is `value` (no off-by-one from `$self`).
    sig0 = client.request('textDocument/signatureHelp', at(path, SOURCE, 'b.put(0 42)', len('b.put(')))
    assert sig0 and sig0['signatures'], sig0
    s0 = sig0['signatures'][sig0['activeSignature']]
    assert '$self' not in s0['label'], s0
    assert s0['label'] == 'Box<int64>.put=(slot:int64 value:int64):>void', s0
    assert sig0['activeParameter'] == 0, sig0

    sig1 = client.request('textDocument/signatureHelp', at(path, SOURCE, 'b.put(0 42)', len('b.put(0 ')))
    assert sig1['activeParameter'] == 1, sig1

    # Signature help on intra-method bare call: arg 0 is `slot`, arg 1 is `value`.
    sig_in = client.request('textDocument/signatureHelp', at(path, SOURCE, 'push_pair(slot value)', len('push_pair(slot ')))
    assert sig_in and sig_in['signatures'], sig_in
    assert '$self' not in sig_in['signatures'][0]['label'], sig_in
    assert sig_in['activeParameter'] == 1, sig_in

    # Completion after `b.` hides `$self` in method detail.
    edited = SOURCE.replace('b.put(0 42)', 'b.put(0 42)\n    let _ = b.')
    client.set_text(path.as_uri(), edited, 2)
    comp = client.request('textDocument/completion', {
        **at(path, edited, 'let _ = b.', len('let _ = b.')),
        'context': {'triggerKind': 2, 'triggerCharacter': '.'},
    })
    items = {it['label']: it for it in comp['items']}
    assert 'put' in items and '$self' not in items['put'].get('detail', ''), items.get('put')
    assert 'Box<T>.put=(slot:int64 value:T):>void' in items['put'].get('detail', ''), items['put']
