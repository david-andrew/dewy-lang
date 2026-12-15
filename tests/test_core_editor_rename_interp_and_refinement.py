"""Rename updates string self-append interpolations and record field refinement terms."""
# Covers compiler/checker_append_assign.dewy, compiler/ide_decls.dewy.
import subprocess
import pytest

from tests.test_core_editor_features import Client, compiler_path, position
from tests.waiting import patience

SOURCE = '''Grid:type = [
    rows:int64<rows >=? 0>
    cols:int64<cols >=? 0>
    active_row:int64<0 <=? active_row and active_row <=? rows> = 0

    area = ():>int => rows * cols
]

collect = (parts:array<string>):>string => {
    let raw = ""
    loop p in parts {
        raw = "{raw}{p}"
    }
    raw
}

main = ():>void => {
    let g = Grid[rows=3 cols=4 active_row=2]
    printl("{g.rows} {g.area} {collect(["a" "b"])}")
}
'''


def apply_edits(text, edits):
    lines = text.splitlines(keepends=True)

    def to_off(pos):
        base = sum(len(l) for l in lines[:pos['line']])
        return base + pos['character']

    spans = sorted(((to_off(e['range']['start']), to_off(e['range']['end']), e['newText']) for e in edits),
                   key=lambda x: (x[0], x[1]), reverse=True)
    out = text
    for a, b, rep in spans:
        out = out[:a] + rep + out[b:]
    return out


def test_rename_updates_interp_append_and_field_refinement(tmp_path):
    compiler = compiler_path()
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler, tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        assert not [d for d in diags if d['severity'] == 1], diags

        # 1. Rename local `raw` used in `raw = "{raw}{p}"`.
        ren_local = client.request('textDocument/rename', {
            'textDocument': {'uri': path.as_uri()},
            'position': position(SOURCE, 'let raw = ""', len('let ')),
            'newName': 'buf',
        })
        edits_local = ren_local['changes'][path.as_uri()]
        new_local = apply_edits(SOURCE, edits_local)
        assert 'buf = "{buf}{p}"' in new_local, new_local
        check_local = tmp_path / 'renamed_local.dewy'
        check_local.write_text(new_local)
        res = subprocess.run([str(compiler), 'check', str(check_local)], capture_output=True, text=True, timeout=patience(30))
        assert res.returncode == 0, res.stdout + res.stderr

        # 2. Rename field `rows` referenced in its own and sibling refinement predicates.
        ren_field = client.request('textDocument/rename', {
            'textDocument': {'uri': path.as_uri()},
            'position': position(SOURCE, 'rows:int64'),
            'newName': 'height',
        })
        edits_field = ren_field['changes'][path.as_uri()]
        new_field = apply_edits(SOURCE, edits_field)
        assert 'height:int64<height >=? 0>' in new_field, new_field
        assert 'active_row <=? height>' in new_field, new_field
        check_field = tmp_path / 'renamed_field.dewy'
        check_field.write_text(new_field)
        res2 = subprocess.run([str(compiler), 'check', str(check_field)], capture_output=True, text=True, timeout=patience(30))
        assert res2.returncode == 0, res2.stdout + res2.stderr
    finally:
        client.close()
