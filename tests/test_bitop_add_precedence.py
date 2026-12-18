"""`&` and `|` next to an unparenthesized `+` or `-` warn with both readings, as shifts do
(compiler/dewy_reader.dewy, rd_dc_shift_add_habit).

Go binds `&` as tightly as `*` and `|` as `+`, so Go's `x>>1&m + x&m` sums two masked
values; written the same way in Dewy it masks `m + x`. The warning names both readings,
each of which compiles without it, and shows in the editor's hover.
"""
from __future__ import annotations

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.test_habit_warnings import check_source, run_source

CASES = [
    ('(x >> 1) & m + x & m', '`+` binds tighter than `&`', '((x >> 1) & m) + x', '(x >> 1) & (m + x)'),
    ('x | m - 1', '`-` binds tighter than `|`', '(x | m) - 1', 'x | (m - 1)'),
    ('x - 1 & m', '`-` binds tighter than `&`', 'x - (1 & m)', '(x - 1) & m'),
    ('x + 1 | m', '`+` binds tighter than `|`', 'x + (1 | m)', '(x + 1) | m'),
]


def program(expr: str) -> str:
    return f'main = () => {{\n    let x:uint64 = 0xff\n    let m:uint64 = 0x55\n    printl({expr})\n}}\n'


def test_bitop_next_to_sum_warns_with_both_readings(compiler, tmp_path):
    for i, (expr, want, first, keep) in enumerate(CASES):
        res = check_source(compiler, tmp_path, f'case{i}.dewy', program(expr))
        assert res.returncode == 0, (expr, res.stderr)
        assert want in res.stderr, (expr, res.stderr)
        assert f'write `{first}`' in res.stderr and f'or `{keep}` to keep this meaning' in res.stderr, (expr, res.stderr)
        for j, repaired in enumerate([first, keep]):
            fixed = check_source(compiler, tmp_path, f'case{i}_{j}.dewy', program(repaired))
            assert fixed.returncode == 0, (repaired, fixed.stderr)
            assert 'binds tighter than' not in fixed.stderr, (repaired, fixed.stderr)


def test_parenthesized_and_type_uses_do_not_warn(compiler, tmp_path):
    source = '''Point:type = [x:int64 y:int64]
Named:type = Point & [name:string]
main = () => {
    let x:uint64 = 0xff
    let m:uint64 = 0x55
    let maybe:int64 | none = 3
    let p = Named[1 2 "p"]
    printl("{((x >> 1) & m) + (x & m)} {x | (m - 1)} {(x - 1) & m} {maybe ?? 0} {p.name}")
}
'''
    res = run_source(compiler, tmp_path, 'quiet.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert 'warning:' not in res.stderr, res.stderr
    assert res.stdout.strip() == '170 255 84 3 p', res.stdout


def test_bitop_sum_warning_in_hover(compiler, tmp_path, monkeypatch):
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    root = tmp_path / 'lsp'
    root.mkdir()
    client = Client(compiler, root)
    try:
        path = root / 'bits.dewy'
        source = program('(x >> 1) & m + x & m')
        path.write_text(source)
        diags = client.set_text(path.as_uri(), source, 1)
        matching = [d for d in diags if '`+` binds tighter than `&`' in d.get('message', '')]
        assert matching, diags
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': matching[0]['range']['start'],
        })
        assert hover is not None
        assert '`+` binds tighter than `&`' in hover.get('contents', {}).get('value', ''), hover
    finally:
        client.close()
