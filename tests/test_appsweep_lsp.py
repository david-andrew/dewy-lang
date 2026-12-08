"""Multi-file LSP regression checks: offset-0 module collision and operator rename."""
# Covers compiler/lsp_fixes.dewy, compiler/lsp_handlers.dewy.
from pathlib import Path

from tests.test_core_editor_features import Client, compiler_path, position

TYPES = '''User:type = [id:int64 name:string]
'''

SVC = '''import p"../pkg_a/types.dewy" as types

make_user = (id:int64 name:string):>types.User => types.User[id name]
'''

MAIN = '''import p"../pkg_b/svc.dewy" as svc
from p"../pkg_a/types.dewy" import User

show = (u:User):>string => u.name

main = ():>void => {
    let u = svc.make_user(1 "Ada")
    printl(show(u))
}
'''

VEC = '''Vec:type = [
    x:int64
    y:int64
    __add__ = (o:Vec):>Vec => Vec[x + o.x y + o.y]
]
'''

VEC_MAIN = '''from p"vec.dewy" import Vec

main = ():>void => {
    let a = Vec[1 2]
    let b = Vec[3 4]
    let c = a + b
    printl("{c.x} {c.y}")
}
'''


def _apply_edits(text, edits):
    lines = text.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))

    def to_off(pos):
        return starts[pos['line']] + pos['character']

    ordered = sorted(edits, key=lambda e: to_off(e['range']['start']), reverse=True)
    out = text
    for edit in ordered:
        a = to_off(edit['range']['start'])
        b = to_off(edit['range']['end'])
        out = out[:a] + edit['newText'] + out[b:]
    return out


def test_offset_zero_symbol_does_not_collide_with_module_refs(tmp_path):
    pkg_a = tmp_path / 'pkg_a'
    pkg_b = tmp_path / 'pkg_b'
    cmd = tmp_path / 'cmd'
    for d in (pkg_a, pkg_b, cmd):
        d.mkdir()
    p_types = pkg_a / 'types.dewy'
    p_svc = pkg_b / 'svc.dewy'
    p_main = cmd / 'main.dewy'
    p_types.write_text(TYPES)
    p_svc.write_text(SVC)
    p_main.write_text(MAIN)

    client = Client(compiler_path(), tmp_path)
    try:
        # Open importer first so module refs at offset 0 are indexed before types.dewy's own decl.
        for path, text in ((p_svc, SVC), (p_main, MAIN), (p_types, TYPES)):
            diags = client.set_text(path.as_uri(), text, 1)
            assert not [d for d in diags if d['severity'] == 1], (path, diags)

        # References on User (at pkg_a/types.dewy byte 0) must not include module import paths or aliases.
        refs = client.request('textDocument/references', {
            'textDocument': {'uri': p_types.as_uri()},
            'position': position(TYPES, 'User'),
            'context': {'includeDeclaration': True},
        })
        by_uri = {}
        for ref in refs:
            by_uri.setdefault(ref['uri'], []).append(ref['range'])
        assert len(by_uri.get(p_types.as_uri(), [])) == 1, refs
        assert len(by_uri.get(p_svc.as_uri(), [])) == 2, refs
        assert len(by_uri.get(p_main.as_uri(), [])) == 2, refs
        for r in by_uri[p_svc.as_uri()]:
            assert r['start']['line'] == 2, r

        # Document highlight on User in svc.dewy must not highlight `types` or the import path.
        hi = client.request('textDocument/documentHighlight', {
            'textDocument': {'uri': p_svc.as_uri()},
            'position': position(SVC, 'types.User', 6),
        })
        assert len(hi) == 2 and all(h['range']['start']['line'] == 2 for h in hi), hi

        # Rename User -> Account must only touch User, leaving import paths and `types` intact.
        edit = client.request('textDocument/rename', {
            'textDocument': {'uri': p_types.as_uri()},
            'position': position(TYPES, 'User'),
            'newName': 'Account',
        })
        changes = edit['changes']
        new_types = _apply_edits(TYPES, changes[p_types.as_uri()])
        new_svc = _apply_edits(SVC, changes[p_svc.as_uri()])
        new_main = _apply_edits(MAIN, changes[p_main.as_uri()])
        assert new_types == 'Account:type = [id:int64 name:string]\n'
        assert 'import p"../pkg_a/types.dewy" as types' in new_svc
        assert '=> types.Account[id name]' in new_svc
        assert 'from p"../pkg_a/types.dewy" import Account' in new_main
        assert 'show = (u:Account)' in new_main

        # Import path `../pkg_a/types.dewy` in svc.dewy must still be recognized as a module, not User.
        prep = client.request_raw('textDocument/prepareRename', {
            'textDocument': {'uri': p_svc.as_uri()},
            'position': position(SVC, '../pkg_a/types.dewy'),
        })
        assert 'error' in prep and 'module' in prep['error']['message'], prep

        mod_def = client.request('textDocument/definition', {
            'textDocument': {'uri': p_svc.as_uri()},
            'position': position(SVC, 'types.User'),
        })
        assert Path(mod_def['uri'].removeprefix('file://')) == p_types.resolve(), mod_def
        assert mod_def['range'] == {'start': {'line': 0, 'character': 0}, 'end': {'line': 0, 'character': 0}}, mod_def
    finally:
        client.close()


def test_operator_overload_rename_is_rejected_across_files(tmp_path):
    p_vec = tmp_path / 'vec.dewy'
    p_main = tmp_path / 'main.dewy'
    p_vec.write_text(VEC)
    p_main.write_text(VEC_MAIN)

    client = Client(compiler_path(), tmp_path)
    try:
        for path, text in ((p_vec, VEC), (p_main, VEC_MAIN)):
            diags = client.set_text(path.as_uri(), text, 1)
            assert not [d for d in diags if d['severity'] == 1], (path, diags)

        # Go-to-definition on cross-file `+` still jumps to Vec.__add__.
        op_def = client.request('textDocument/definition', {
            'textDocument': {'uri': p_main.as_uri()},
            'position': position(VEC_MAIN, 'a + b', 2),
        })
        assert op_def is not None and op_def['uri'] == p_vec.as_uri() and op_def['range']['start']['line'] == 3, op_def

        # Neither `+` nor `__add__` may be renamed (renaming would corrupt operator syntax).
        for path, pos in (
            (p_main, position(VEC_MAIN, 'a + b', 2)),
            (p_vec, position(VEC, '__add__')),
        ):
            prep = client.request_raw('textDocument/prepareRename', {
                'textDocument': {'uri': path.as_uri()},
                'position': pos,
            })
            assert 'error' in prep and 'operator' in prep['error']['message'], prep
            ren = client.request_raw('textDocument/rename', {
                'textDocument': {'uri': path.as_uri()},
                'position': pos,
                'newName': 'plus',
            })
            assert 'error' in ren and 'operator' in ren['error']['message'], ren
    finally:
        client.close()
