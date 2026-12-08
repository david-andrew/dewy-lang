"""LSP references, highlights, and rename on local `import ... as alias` bindings."""
# Covers compiler/ide_decls.dewy, compiler/lsp_handlers.dewy.
from tests.test_appsweep_lsp import _apply_edits
from tests.test_core_editor_features import Client, compiler_path, position

STORAGE = '''const DEFAULT_LIMIT = 5
Item:type = [id:int64 name:string]
Box:type = <T>[value:T]
load = ():>Item => Item[1 "milk"]
wrap = <T>(x:T):>Box<T> => Box<T>[x]
'''

MAIN = '''import p"storage.dewy" as storage

helper = (x:storage.Item | int64):>int64 => {
    match x {
        it:storage.Item => it.id
        n:int64 => n
    }
}

main = ():>void => {
    let a:storage.Item = storage.Item[storage.DEFAULT_LIMIT "egg"]
    let b = storage.load()
    let c:storage.Box<int64> = storage.wrap<int64>(helper(a) + b.id)
    printl(c.value)
}
'''

OTHER = '''import p"storage.dewy" as storage

other_fn = ():>int64 => storage.DEFAULT_LIMIT
'''

LIB_ALIAS = '''import net as n

main = ():>void => {
    let _ = n.tcp_listen(0 "127.0.0.1")
}
'''

LIB_UNALIASED = '''import net

main = ():>void => {
    let _ = net.tcp_listen(0 "127.0.0.1")
}
'''


def test_path_import_alias_references_highlight_and_rename(tmp_path):
    p_storage = tmp_path / 'storage.dewy'
    p_main = tmp_path / 'main.dewy'
    p_other = tmp_path / 'other.dewy'
    p_storage.write_text(STORAGE)
    p_main.write_text(MAIN)
    p_other.write_text(OTHER)

    client = Client(compiler_path(), tmp_path)
    try:
        for path, text in ((p_storage, STORAGE), (p_main, MAIN), (p_other, OTHER)):
            diags = client.set_text(path.as_uri(), text, 1)
            assert not [d for d in diags if d['severity'] == 1], (path, diags)

        alias_pos = position(MAIN, 'as storage', 3)
        use_pos = position(MAIN, 'storage.load()')

        # References on `as storage` at the import line (with and without declaration).
        refs_with = client.request('textDocument/references', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': alias_pos,
            'context': {'includeDeclaration': True},
        })
        refs_without = client.request('textDocument/references', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': alias_pos,
            'context': {'includeDeclaration': False},
        })
        # All references stay in main.dewy (never p"storage.dewy" and never other.dewy).
        assert all(r['uri'] == p_main.as_uri() for r in refs_with), refs_with
        assert len(refs_with) == 9, refs_with  # 1 binding + 8 uses
        assert len(refs_without) == 8, refs_without
        assert all(r['range']['start']['line'] > 0 for r in refs_without), refs_without
        # The import-line binding is `as storage` (col 26), not inside `p"storage.dewy"` (col 9).
        line0 = [r for r in refs_with if r['range']['start']['line'] == 0]
        assert len(line0) == 1 and line0[0]['range']['start']['character'] == alias_pos['character'], line0

        # References from a use site return the exact same set.
        refs_from_use = client.request('textDocument/references', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': use_pos,
            'context': {'includeDeclaration': True},
        })
        assert refs_from_use == refs_with, (refs_from_use, refs_with)

        # Document highlight marks `as storage` as write (3) and uses as read (2).
        hi = client.request('textDocument/documentHighlight', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': alias_pos,
        })
        assert len(hi) == 9, hi
        writes = [h for h in hi if h['kind'] == 3]
        reads = [h for h in hi if h['kind'] == 2]
        assert len(writes) == 1 and writes[0]['range']['start'] == alias_pos, writes
        assert len(reads) == 8, reads

        # prepareRename works at both `as storage` and use sites, and rejects `p"storage.dewy"`.
        for pos in (alias_pos, use_pos):
            prep = client.request('textDocument/prepareRename', {
                'textDocument': {'uri': p_main.as_uri()},
                'position': pos,
            })
            assert prep['start'] == pos, (prep, pos)
            assert prep['end']['character'] == pos['character'] + len('storage'), prep

        path_prep = client.request_raw('textDocument/prepareRename', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': position(MAIN, 'storage.dewy'),
        })
        assert 'error' in path_prep and 'module' in path_prep['error']['message'], path_prep

        # Rename from `as storage` updates only main.dewy (not p"storage.dewy", not other.dewy).
        edit = client.request('textDocument/rename', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': alias_pos,
            'newName': 'store',
        })
        assert list(edit['changes'].keys()) == [p_main.as_uri()], edit
        edit_from_use = client.request('textDocument/rename', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': use_pos,
            'newName': 'store',
        })
        assert edit_from_use == edit, (edit_from_use, edit)

        new_main = _apply_edits(MAIN, edit['changes'][p_main.as_uri()])
        assert 'import p"storage.dewy" as store\n' in new_main, new_main
        assert new_main.count('storage.') == 1, new_main  # only inside p"storage.dewy"
        assert new_main.count('store.') == 8, new_main

        # Clash detection still protects existing names in the file.
        clash = client.request_raw('textDocument/rename', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': alias_pos,
            'newName': 'helper',
        })
        assert 'error' in clash and 'declared already' in clash['error']['message'], clash

        # Re-checking main.dewy after applying the rename succeeds cleanly.
        diags = client.set_text(p_main.as_uri(), new_main, 2)
        assert not [d for d in diags if d['severity'] == 1], diags
    finally:
        client.close()


def test_library_import_alias_vs_unaliased_module(tmp_path):
    p_alias = tmp_path / 'aliased.dewy'
    p_plain = tmp_path / 'plain.dewy'
    p_alias.write_text(LIB_ALIAS)
    p_plain.write_text(LIB_UNALIASED)

    client = Client(compiler_path(), tmp_path)
    try:
        for path, text in ((p_alias, LIB_ALIAS), (p_plain, LIB_UNALIASED)):
            diags = client.set_text(path.as_uri(), text, 1)
            assert not [d for d in diags if d['severity'] == 1], (path, diags)

        # `import net as n`: references on `n` and rename `n` -> `net_mod` and `n` -> `net`.
        n_pos = position(LIB_ALIAS, 'as n', 3)
        refs = client.request('textDocument/references', {
            'textDocument': {'uri': p_alias.as_uri()},
            'position': n_pos,
            'context': {'includeDeclaration': True},
        })
        assert len(refs) == 2 and all(r['uri'] == p_alias.as_uri() for r in refs), refs

        edit = client.request('textDocument/rename', {
            'textDocument': {'uri': p_alias.as_uri()},
            'position': n_pos,
            'newName': 'net_mod',
        })
        renamed = _apply_edits(LIB_ALIAS, edit['changes'][p_alias.as_uri()])
        assert 'import net as net_mod\n' in renamed and 'net_mod.tcp_listen' in renamed, renamed

        edit_same = client.request('textDocument/rename', {
            'textDocument': {'uri': p_alias.as_uri()},
            'position': n_pos,
            'newName': 'net',
        })
        renamed_same = _apply_edits(LIB_ALIAS, edit_same['changes'][p_alias.as_uri()])
        assert 'import net as net\n' in renamed_same and 'net.tcp_listen' in renamed_same, renamed_same

        # Unaliased `import net` cannot be renamed.
        prep = client.request_raw('textDocument/prepareRename', {
            'textDocument': {'uri': p_plain.as_uri()},
            'position': position(LIB_UNALIASED, 'net.tcp_listen'),
        })
        assert 'error' in prep and 'module' in prep['error']['message'], prep
    finally:
        client.close()
