"""Habit errors name their one-step repair in the user's own names; hover shows it and the
quick fix applies exactly that repair (compiler/lsp_spelled_fixes.dewy).

Covers the messages from compiler/dewy_reader.dewy (`!=?`, `[:]`, a row-spreading
comprehension, a half-open range type, `@` on a parameter's type, reserved and keyword
names, ragged rows), compiler/dewy_lex.dewy (a `{` that never closes), compiler/
member_receivers.dewy and compiler/pending_sets.dewy (`set.add`), compiler/checks_istype.dewy
(`is? none` on a search), compiler/checks_assign_hooks.dewy (`+=` on text),
compiler/expr_source_hints.dewy (row breaks in a typed literal), compiler/dewy_node_rare.dewy
and compiler/lsp_fixes.dewy.
"""
import pytest

from tests.test_aoc4_diagnostics_lsp import apply_edits
from tests.test_core_editor_features import Client, compiler_path


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def diagnose(client, tmp_path, name, source, want):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    hit = [d for d in diags if want in d['message']]
    assert hit, diags
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': hit[0]['range']['start'],
    })
    assert hover is not None and want in hover['contents']['value'], hover
    return path, hit


def fixed(client, path, source, hit):
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': path.as_uri()},
        'range': hit[0]['range'],
        'context': {'diagnostics': hit},
    })
    assert actions, 'expected a quick fix'
    return apply_edits(source, actions[0]['edit']['changes'][path.as_uri()])


CASES = [
    # (name, source, message, text the quick fix gives)
    ('bang_eq',
     'f = (a:int b:int):>int => {\n    if a !=? b { return 1 }\n    if b !=? 0 { return 2 }\n    0\n}\n'
     'main = () => printl(f(1 2))\n',
     "replace `!=?` with `not=?` here and on line 3",
     '    if a not=? b { return 1 }\n    if b not=? 0 { return 2 }\n'),
    ('set_add',
     'main = () => {\n    let seen:set<int> = []\n    let n = 4\n    seen.add(n)\n    printl(seen)\n}\n',
     'replace `seen.add(n)` with `seen.push(n)`',
     '    seen.push(n)\n'),
    ('flatten',
     'main = () => {\n    let rows = [[1 2] [3 4]]\n    let flat = [loop row in rows row...]\n    printl(flat)\n}\n',
     'replace `[loop row in rows row...]` with `rows.flatten`',
     '    let flat = rows.flatten\n'),
    ('empty_dict',
     'main = () => {\n    let d:dict<string int> = [:]\n    printl(d.length)\n}\n',
     'replace `[:]` with `[]`',
     '    let d:dict<string int> = []\n'),
    ('half_open',
     'digit = (base:int64<(2..36]>):>int64 => base\nmain = () => printl(digit(16))\n',
     'replace `int64<(2..36]>` with `int64<n => 2 <? n <=? 36>`',
     'digit = (base:int64<n => 2 <? n <=? 36>):>int64 => base\n'),
    ('place_type',
     'bump = (xs:@array<int>):>void => { xs[0] = 1 }\nmain = () => {\n    let xs = [0 0]\n    bump(@xs)\n    printl(xs)\n}\n',
     'Replace `xs:@` with `@xs:` and keep the type after it; callers pass a place with `@`, as in `bump(@xs)`',
     'bump = (@xs:array<int>):>void'),
    ('missing',
     'main = () => {\n    let at = "a. b".find(". ")\n    if at is? none printl("no")\n}\n',
     'so replace `none` with `Missing` (`is? Missing`)',
     '    if at is? Missing printl("no")\n'),
    ('text_plus',
     'main = () => {\n    let out = ""\n    loop _ in [0..3) { out += "#" }\n    printl(out)\n}\n',
     'Write `out = "{out}#"`',
     '    loop _ in [0..3) { out = "{out}#" }\n'),
    ('brace',
     'main = () => {\n    let opening = "([{"\n    printl(opening)\n}\n',
     'for literal braces write `"([\\{"`',
     '    let opening = "([\\{"\n'),
    ('ragged',
     'main = () => {\n    let lines:array<[int64 int64]> = [\n        [0 1] [2 3] [4 5]\n        [6 7] [8 9]\n    ]\n'
     '    printl(lines.length)\n}\n',
     'for one row, end line 3 with `\\`',
     '        [0 1] [2 3] [4 5] \\\n'),
    ('reserved',
     'span = (start:int end:int):>int => {\n    let width = end - start\n    printl"{end}: end"\n'
     '    loop i in [start..end) { printl(i) }\n    width\n}\n'
     'other = (end:int):>int => end\nmain = () => printl(span(1 4) + other(2))\n',
     "'end' is reserved, not a name: inside brackets it is the last index, as in `xs[end]`. "
     'Rename it to `end_` here and where you use it',
     'span = (start:int end_:int):>int => {\n    let width = end_ - start\n    printl"{end_}: end"\n'
     '    loop i in [start..end_) { printl(i) }\n'),
    ('keyword',
     'move = (from:int to:int):>int => {\n    from + to\n}\nmain = () => printl(move(1 2))\n',
     '`from` is a keyword, so it cannot name a variable, parameter or field. Rename it to `from_` here and where you use it.',
     'move = (from_:int to:int):>int => {\n    from_ + to\n}\n'),
]


@pytest.mark.parametrize('name, source, want, after', CASES, ids=[c[0] for c in CASES])
def test_message_names_repair_and_quick_fix_applies_it(client, tmp_path, name, source, want, after):
    path, hit = diagnose(client, tmp_path, name, source, want)
    result = fixed(client, path, source, hit)
    assert after in result, result


def test_reserved_rename_stays_in_its_definition(client, tmp_path):
    name, source, want, _ = next(c for c in CASES if c[0] == 'reserved')
    path, hit = diagnose(client, tmp_path, name, source, want)
    result = fixed(client, path, source, hit)
    # (the next definition's `end` is its own: its own diagnostic renames it)
    assert 'other = (end:int):>int => end\n' in result, result


def test_bind_first_message_for_text_plus_match(client, tmp_path):
    source = ('escape = (line:string):>string => {\n    let out:string = ""\n    loop c in line {\n'
              '        out += match c {\n            "&" => "&amp;"\n            _ => c\n        }\n    }\n    out\n}\n'
              'main = () => printl(escape("a&b"))\n')
    path, hit = diagnose(client, tmp_path, 'bind', source,
                         'Replace `out +=` with `let part =`, then write `out = "{out}{part}"` after it')
    # (two steps: no single-edit quick fix claims to repair it)
    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': path.as_uri()},
        'range': hit[0]['range'],
        'context': {'diagnostics': hit},
    })
    assert not any('let part' in a['title'] for a in actions or []), actions
