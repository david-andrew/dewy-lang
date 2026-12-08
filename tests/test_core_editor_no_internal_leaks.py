"""Hover, completion, and signature help never leak internal library types, fields, or .jo paths."""
# Covers compiler/ide_decls.dewy, compiler/ide_index.dewy, compiler/ide_text.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''import net

use_lock = (store:Mutex<int64>):>int64 => {
    let v = @(store.lock())
    v += 1
    v
}

check_net = ():>void | net.NetError | Canceled => {
    let conn = net.tcp_connect("127.0.0.1" 0) or_throw
    net.tcp_close(conn)
}

main = ():>void => {
    let a = args()
    let m = min(1 2 3)
    let _ = p"missing.txt".read_text()
    let p = Pool<int64>[]
    let c = atomic(0)
    let store = mutex(int64(0))
    let _ = use_lock(store)
    let s = "hello"
    let _ = check_net()
    printl("{a.length} {m} {p.items.length} {c.load()} {s.length}")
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


def hover_value(client, path, text, needle, offset=0, nth=0):
    res = client.request('textDocument/hover', at(path, text, needle, offset, nth))
    assert res, f'missing hover at {needle}'
    return res['contents']['value']


def test_hover_and_sig_hide_internal_library_names(session):
    client, path = session
    # `args` and `min` docs never mention `.jo` files.
    h_args = hover_value(client, path, SOURCE, 'args()', 1)
    assert '.jo' not in h_args, h_args

    sig_min = client.request('textDocument/signatureHelp', at(path, SOURCE, 'min(1 2 3)', len('min(')))
    assert sig_min and sig_min['signatures'], sig_min
    sig_blob = str(sig_min)
    assert '__GpuInt' not in sig_blob, sig_blob
    assert 'math.jo' not in sig_blob, sig_blob

    # `read_text` expands `__FileFailure` in other forms too.
    h_rt = hover_value(client, path, SOURCE, 'read_text(', 2)
    assert '__FileFailure' not in h_rt, h_rt

    # `Mutex` and `Mutex.lock` hide `__h`, `__Lock`, `__Held`, and implementation bodies.
    h_mutex = hover_value(client, path, SOURCE, 'Mutex<int64>', 1)
    assert '__h' not in h_mutex and '__Lock' not in h_mutex and '__Held' not in h_mutex, h_mutex
    assert '__lock_wait' not in h_mutex, h_mutex

    h_lock = hover_value(client, path, SOURCE, 'store.lock()', len('store.'))
    assert '__Held' not in h_lock and '$self' not in h_lock, h_lock
    assert '@int64' in h_lock, h_lock

    # `Pool` and `Atomic` hide private `__` storage fields.
    h_pool = hover_value(client, path, SOURCE, 'Pool<int64>', 1)
    assert '__where' not in h_pool and '__gen' not in h_pool and '__free' not in h_pool, h_pool

    # Bundled module hover shows `module net`, not an internal cache/filesystem path.
    h_net = hover_value(client, path, SOURCE, 'net.tcp_connect', 1)
    assert h_net.startswith('```dewy\nmodule net\n```') and '.dewy' not in h_net, h_net

    # Completion on string expands `__FileFailure` rather than leaking it.
    edited = SOURCE.replace('let s = "hello"', 'let s = "hello"\n    let _c = s.')
    client.set_text(path.as_uri(), edited, 2)
    comp = client.request('textDocument/completion', {
        **at(path, edited, 'let _c = s.', len('let _c = s.')),
        'context': {'triggerKind': 2, 'triggerCharacter': '.'},
    })
    for it in comp['items']:
        detail = it.get('detail', '')
        assert '__FileFailure' not in detail, it
        assert '__PackedNDArray' not in detail, it
        assert '__MapEntries' not in detail, it
