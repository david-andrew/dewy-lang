"""D66 habit warning and LSP quick fix for `text[idx + k..]` after `find(lit)`."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.test_habit_warnings import apply_text_edits, check_source


FIND_HABIT_CASES = [
    (
        'crlf_coalesce',
        'main = () => {\n    text = "GET / HTTP/1.1\\r\\n\\r\\nhello"\n    idx = text.find("\\r\\n\\r\\n") ?? return\n    if idx + 4 <=? text.length {\n        printl(text[idx + 4..])\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `idx + "\\r\\n\\r\\n".length`',
        'text[idx + "\\r\\n\\r\\n".length..]',
    ),
    (
        'crlf_is_int',
        'main = () => {\n    text = "a\\r\\n\\r\\nbcd"\n    idx = text.find("\\r\\n\\r\\n")\n    if idx is? int64 and idx + 4 <=? text.length {\n        printl(text[idx + 4..])\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `idx + "\\r\\n\\r\\n".length`',
        'text[idx + "\\r\\n\\r\\n".length..]',
    ),
    (
        'crlf_match',
        'main = () => {\n    text = "a\\r\\n\\r\\nbcd"\n    match text.find("\\r\\n\\r\\n") {\n        idx: int64 => {\n            if idx + 4 <=? text.length {\n                printl(text[idx + 4..])\n            }\n        }\n        <Missing> => {}\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `idx + "\\r\\n\\r\\n".length`',
        'text[idx + "\\r\\n\\r\\n".length..]',
    ),
    (
        'crlf_local_sep',
        'main = () => {\n    sep = "\\r\\n\\r\\n"\n    text = "a\\r\\n\\r\\nbcd"\n    idx = text.find(sep) ?? return\n    if idx + 4 <=? text.length {\n        printl(text[idx + 4..])\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `idx + sep.length`',
        'text[idx + sep.length..]',
    ),
    (
        'crlf_commuted',
        'main = () => {\n    text = "a\\r\\n\\r\\nbcd"\n    idx = text.find("\\r\\n\\r\\n") ?? return\n    if 4 + idx <=? text.length {\n        printl(text[4 + idx..])\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `"\\r\\n\\r\\n".length + idx`',
        'text["\\r\\n\\r\\n".length + idx..]',
    ),
    (
        'crlf_single_index',
        'main = () => {\n    text = "a\\r\\n\\r\\nbcd"\n    idx = text.find("\\r\\n\\r\\n") ?? return\n    if idx + 4 <? text.length {\n        printl(text[idx + 4])\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `idx + "\\r\\n\\r\\n".length`',
        'text[idx + "\\r\\n\\r\\n".length]',
    ),
    (
        'crlf_rfind',
        'main = () => {\n    text = "a\\r\\n\\r\\nbcd"\n    idx = text.rfind("\\r\\n\\r\\n") ?? return\n    if idx + 4 <=? text.length {\n        printl(text[idx + 4..])\n    }\n}\n',
        '`"\\r\\n\\r\\n"` is 2 characters in Dewy (a CR LF pair is one); write `idx + "\\r\\n\\r\\n".length`',
        'text[idx + "\\r\\n\\r\\n".length..]',
    ),
    (
        'utf8_multibyte',
        'main = () => {\n    text = "go café world"\n    idx = text.find("café") ?? return\n    if idx + 5 <=? text.length {\n        printl(text[idx + 5..])\n    }\n}\n',
        '`"café"` is 4 characters in Dewy (strings index by character, not byte); write `idx + "café".length`',
        'text[idx + "café".length..]',
    ),
    (
        'combining_codepoint',
        'main = () => {\n    text = "a e\\u{0301} bcd"\n    idx = text.find("e\\u{0301}") ?? return\n    if idx + 2 <=? text.length {\n        printl(text[idx + 2..])\n    }\n}\n',
        '`"e\\u{0301}"` is 1 character in Dewy (strings index by grapheme cluster, not code point); write `idx + "e\\u{0301}".length`',
        'text[idx + "e\\u{0301}".length..]',
    ),
    (
        'combining_bytes',
        'main = () => {\n    text = "a e\\u{0301} bcd"\n    idx = text.find("e\\u{0301}") ?? return\n    if idx + 3 <=? text.length {\n        printl(text[idx + 3..])\n    }\n}\n',
        '`"e\\u{0301}"` is 1 character in Dewy (strings index by character, not byte); write `idx + "e\\u{0301}".length`',
        'text[idx + "e\\u{0301}".length..]',
    ),
]


@pytest.mark.parametrize('case_id,source,want_warn,_want_fix', FIND_HABIT_CASES, ids=[c[0] for c in FIND_HABIT_CASES])
def test_find_offset_habit_warning_silencing_and_bulletproof(
    compiler, tmp_path, case_id, source, want_warn, _want_fix
):
    res = check_source(compiler, tmp_path, f'{case_id}.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert want_warn in res.stderr, res.stderr
    assert 'split_once' not in res.stderr, res.stderr

    silenced = check_source(compiler, tmp_path, f'{case_id}_quiet.dewy', f'$no_habit_warnings\n{source}')
    assert silenced.returncode == 0, (silenced.stdout, silenced.stderr)
    assert 'warning:' not in silenced.stderr, silenced.stderr

    bp = check_source(compiler, tmp_path, f'{case_id}_bp.dewy', f'$bulletproof\n{source}')
    warn_lines = [line for line in bp.stderr.splitlines() if want_warn in line]
    assert warn_lines, bp.stderr
    assert all('warning:' in line and 'error:' not in line for line in warn_lines), warn_lines


def test_find_offset_controls_emit_no_warning(compiler, tmp_path):
    source = '''main = () => {
    text = "GET / HTTP/1.1\\r\\n\\r\\nhello"
    idx = text.find("\\r\\n\\r\\n") ?? return
    a = text[idx + "\\r\\n\\r\\n".length..]
    b = text[idx + 2..]
    c = if idx + 3 <=? text.length { text[idx + 3..] } else { "" }
    plain = "hello abcd world"
    j = plain.find("abcd") ?? return
    d = plain[j + 4..]
    printl("{a} {b} {c} {d}")
}
'''
    res = check_source(compiler, tmp_path, 'controls.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert 'warning:' not in res.stderr, res.stderr


def test_find_offset_lsp_quickfix(compiler, tmp_path, monkeypatch):
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    root = tmp_path / 'lsp_find_habit'
    root.mkdir()
    client = Client(compiler, root)
    try:
        for case_id, source, want_warn, want_fix in FIND_HABIT_CASES:
            file_path = root / f'{case_id}.dewy'
            file_path.write_text(source)
            uri = file_path.as_uri()
            diags = client.set_text(uri, source, 1)
            matching = [d for d in diags if want_warn in d.get('message', '')]
            assert matching, (case_id, diags)
            dg = matching[0]
            assert dg.get('severity') == 2, (case_id, dg)

            actions = client.request('textDocument/codeAction', {
                'textDocument': {'uri': uri},
                'range': dg['range'],
                'context': {'diagnostics': [dg]},
            })
            assert actions, (case_id, actions)
            preferred = [a for a in actions if a.get('isPreferred') is True]
            assert len(preferred) == 1, (case_id, actions)
            edits = preferred[0]['edit']['changes'][uri]
            fixed = apply_text_edits(source, edits)
            assert want_fix in fixed, (case_id, fixed)

            # Re-check the rewritten source: 0 warnings, 0 errors.
            chk = check_source(compiler, tmp_path, f'{case_id}_fixed.dewy', fixed)
            assert chk.returncode == 0, (case_id, fixed, chk.stderr)
            assert 'warning:' not in chk.stderr, (case_id, fixed, chk.stderr)
    finally:
        client.close()
