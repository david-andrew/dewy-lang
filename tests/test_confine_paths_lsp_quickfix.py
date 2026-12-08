"""LSP quick fixes cover both whole-path (`inside a base`) and SafePath/joined-path diagnostics."""
# Covers compiler/lsp_fixes.dewy and compiler/safe_path_walk.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def _apply_single_edit(text, edit):
    lines = text.splitlines(keepends=True)
    start = edit['range']['start']
    end = edit['range']['end']
    a = sum(len(lines[i]) for i in range(start['line'])) + start['character']
    b = sum(len(lines[i]) for i in range(end['line'])) + end['character']
    return text[:a] + edit['newText'] + text[b:]


WHOLE_PATH_METHOD = '''$confine_external_paths
let root = p"/srv/data"
check = (raw:string):>bool | PathEscape => {
    let f = p(raw)
    f.exists
}
main = () => {
    let a = args()
    if a.length >? 0 { let _ = check(a[0]) }
}
'''

SAFE_PATH_PARAM = '''let root = p"/srv/data"
serve = (f:SafePath):>bool => f.exists
check = (raw:string):>bool | PathEscape => {
    let f = p(raw)
    serve(f)
}
main = () => {
    let a = args()
    if a.length >? 0 { let _ = check(a[0]) }
}
'''

JOINED_PATH_STRICT = '''$confine_external_paths
let root = p"/srv/data"
check = (raw:string):>bool | PathEscape => {
    let f = p"{root}/{raw}"
    f.exists
}
main = () => {
    let a = args()
    if a.length >? 0 { let _ = check(a[0]) }
}
'''


def test_confine_paths_quick_fixes_cover_all_forms(client, tmp_path):
    source = tmp_path / 'main.dewy'
    source.write_text('main = () => {}\n')
    uri = source.as_uri()

    # 1. Whole external path under $confine_external_paths ("is not proven to stay inside a base").
    diags = client.set_text(uri, WHOLE_PATH_METHOD, 1)
    errs = [d for d in diags if d['severity'] == 1 and 'is not proven to stay inside a base' in d['message']]
    assert len(errs) == 1, diags
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': uri},
        'range': errs[0]['range'],
        'context': {'diagnostics': errs},
    })
    assert len(actions) == 1, actions
    edits = actions[0]['edit']['changes'][uri]
    assert [e['newText'] for e in edits] == ['(root.confine(f) or_throw)'], edits
    fixed = _apply_single_edit(WHOLE_PATH_METHOD, edits[0])
    assert '(root.confine(f) or_throw).exists' in fixed, fixed
    after = client.set_text(uri, fixed, 2)
    assert not [d for d in after if d['severity'] == 1], after

    # 2. SafePath parameter mismatch ("is not proven to stay inside its base").
    diags = client.set_text(uri, SAFE_PATH_PARAM, 3)
    errs = [d for d in diags if d['severity'] == 1 and 'is not proven to stay inside its base' in d['message']]
    assert len(errs) == 1, diags
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': uri},
        'range': errs[0]['range'],
        'context': {'diagnostics': errs},
    })
    assert len(actions) == 1, actions
    edits = actions[0]['edit']['changes'][uri]
    assert [e['newText'] for e in edits] == ['root.confine(f) or_throw'], edits
    fixed = _apply_single_edit(SAFE_PATH_PARAM, edits[0])
    assert 'serve(root.confine(f) or_throw)' in fixed, fixed
    after = client.set_text(uri, fixed, 4)
    assert not [d for d in after if d['severity'] == 1], after

    # 3. Joined traversal path under $confine_external_paths ("may escape its base").
    diags = client.set_text(uri, JOINED_PATH_STRICT, 5)
    errs = [d for d in diags if d['severity'] == 1 and 'may escape its base' in d['message']]
    assert len(errs) == 1, diags
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': uri},
        'range': errs[0]['range'],
        'context': {'diagnostics': errs},
    })
    assert len(actions) == 1, actions
    edits = actions[0]['edit']['changes'][uri]
    assert [e['newText'] for e in edits] == ['(root.confine(f) or_throw)'], edits
    fixed = _apply_single_edit(JOINED_PATH_STRICT, edits[0])
    assert '(root.confine(f) or_throw).exists' in fixed, fixed
    after = client.set_text(uri, fixed, 6)
    assert not [d for d in after if d['severity'] == 1], after
