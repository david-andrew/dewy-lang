"""Behavior, silencing, hover, and dual LSP quick-fix tests for D66 habit warnings.

Covers `habit_warnings` and `lsp_habit_fixes` across all 14 implemented Group A
habit warnings plus the `??` arithmetic precedence extension.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


def apply_text_edits(text: str, edits: list[dict]) -> str:
    """Apply LSP TextEdit list to `text` (handles UTF-16 positions on ASCII test sources)."""
    lines = text.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))

    def to_off(pos: dict) -> int:
        line = pos['line']
        ch = pos['character']
        if line >= len(starts):
            return len(text)
        return starts[line] + ch

    spans = sorted(
        ((to_off(e['range']['start']), to_off(e['range']['end']), e['newText']) for e in edits),
        key=lambda item: (item[0], item[1]),
        reverse=True,
    )
    out = text
    for s, e, rep in spans:
        out = out[:s] + rep + out[e:]
    return out


def check_source(compiler_bin: str, tmp_path: Path, name: str, source: str) -> subprocess.CompletedProcess:
    path = tmp_path / name
    path.write_text(source)
    return subprocess.run(
        [compiler_bin, 'check', str(path)],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=patience(30),
    )


def run_source(compiler_bin: str, tmp_path: Path, name: str, source: str) -> subprocess.CompletedProcess:
    path = tmp_path / name
    path.write_text(source)
    return subprocess.run(
        [compiler_bin, str(path)],
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=patience(30),
    )


# Each case: (id, source, expected_warning_substring, primary_must_contain, secondary_must_contain)
# Both primary and secondary quick-fix rewrites MUST check cleanly with 0 warnings!
HABIT_CASES = [
    (
        '01_bang_assign',
        'f = () => {\n    x = 1\n    y = 2\n    x!=y\n}\nf()\n',
        "gives a new name 'x!'",
        'x not=? y',
        'x! = y',
    ),
    (
        '03_chain_bit_and',
        'f = (a: int b: int c: int d: int):> bool => a <? b & c <? d\nprintl(f(1 3 3 5))\n',
        '`&` binds tighter than comparisons',
        'a <? b and c <? d',
        'a <? (b & c) <? d',
    ),
    (
        '03_chain_eq_bit_and',
        'f = (x: int y: int):> bool => x =? 1 & y =? 2\nprintl(f(1 2))\n',
        '`&` binds tighter than comparisons',
        'x =? 1 and y =? 2',
        'x =? (1 & y) =? 2',
    ),
    (
        '03_chain_bit_or',
        'f = (a: int b: int c: int d: int):> bool => a <? b | c <? d\nprintl(f(1 2 1 5))\n',
        '`|` binds tighter than comparisons',
        'a <? b or c <? d',
        'a <? (b | c) <? d',
    ),
    (
        '05_xor_hex',
        'x = 0xFF ^ 0x0F\nprintl(x)\n',
        'is exponentiation, not bitwise XOR',
        '0xFF xor 0x0F',
        '255 ^ 15',
    ),
    (
        '05_xor_bin',
        'x = 0b1010 ^ 0b1100\nprintl(x)\n',
        'is exponentiation, not bitwise XOR',
        '0b1010 xor 0b1100',
        '10 ^ 12',
    ),
    (
        '05_xor_uint',
        'a: uint32 = 10\nb: uint32 = 3\nprintl(a ^ b)\n',
        'is exponentiation, not bitwise XOR',
        'a xor b',
        'int(a) ^ b',
    ),
    (
        '05_xor_assign',
        'x = 3\nx ^= 2\nprintl(x)\n',
        'raises `x` to the power `2`, not bitwise XOR',
        'x xor= 2',
        'x = x ^ 2',
    ),
    (
        '06_double_minus',
        'x = 5\n--x\nprintl(x)\n',
        'is double negation `-(-x)`, not decrement',
        'x -= 1',
        '-(-x)',
    ),
    (
        '06_double_plus',
        'x = 5\n++x\nprintl(x)\n',
        'is double unary plus `+(+x)`, not increment',
        'x += 1',
        '+(+x)',
    ),
    (
        '07_unary_minus_mod',
        'x = 5\nprintl(-x % 3)\n',
        'unary `-` binds looser than `%`',
        '(-x) % 3',
        '-(x % 3)',
    ),
    (
        '07_unary_minus_floor',
        'x = 5\nprintl(-x // 2)\n',
        'unary `-` binds looser than `//`',
        '(-x) // 2',
        '-(x // 2)',
    ),
    (
        '08_repeat_array',
        'xs = [0; 4]\nprintl(xs.length)\n',
        'is a 2-element array, not `4` copies of `0`',
        'fill(0 4)',
        '[0 4]',
    ),
    (
        '09_string_range',
        'r = "a" .. "z"\nprintl("m" in? r)\n',
        'makes a string interval, not concatenation',
        '"az"',
        '["a".."z"]',
    ),
    (
        '09_string_range_vars',
        'a = "hi "\nb = "dewy"\ns = a .. b\nprintl("k" in? s)\n',
        'makes a string interval, not concatenation',
        '"{a}{b}"',
        '[a..b]',
    ),
    (
        '10_leading_zero_octal',
        'mode = 0755\nprintl(mode)\n',
        'leading zero in `0755` is decimal `755`, not octal',
        '0o755',
        'mode = 755',
    ),
    (
        '11a_misleading_indent_if',
        'x = 0\nok = false\nif ok\n    x = 1\n    x = 2\nprintl(x)\n',
        'this indented line is outside the unbraced `if`',
        'if ok {',
        '\nx = 2\n',
    ),
    (
        '11a_misleading_indent_loop',
        's = 0\nloop i in [0..2)\n    s += i\n    s += 10\nprintl(s)\n',
        'this indented line is outside the unbraced `loop`',
        'loop i in [0..2) {',
        '\ns += 10\n',
    ),
    (
        '11b_dangling_else',
        'a = true\nb = false\nx = 0\nif a\n    if b\n        x = 1\nelse\n    x = 2\nprintl(x)\n',
        'this `else` attaches to the inner `if`',
        'if a {\n',
        '    else\n',
    ),
    (
        '12_return_newline',
        'f = (x: int) => {\n    return\n        x + 1\n}\nf(3)\n',
        '`return` ends at the newline and returns `void`',
        'return (x + 1)',
        'return;\n    x + 1',
    ),
    (
        '13_byval_array_standalone',
        'add_one = (xs: array<int>) => {\n    xs.push(1)\n}\n',
        "parameter 'xs' is passed by value, so mutating it here",
        '@xs: array<int>',
        '_ = xs',
    ),
    (
        '13_byval_array_push',
        'add_one = (xs: array<int>) => {\n    xs.push(1)\n}\nnums = [1 2]\nadd_one(nums)\nprintl(nums.length)\n',
        "parameter 'xs' is passed by value, so mutating it here",
        '@xs: array<int>',
        '_ = xs',
    ),
    (
        '13_byval_array_nested_if',
        'zero_first = (xs: array<int>) => {\n    if xs.length >? 0 {\n        xs[0] = 0\n    }\n}\nnums = [5 6]\nzero_first(nums)\nprintl(nums[0])\n',
        "parameter 'xs' is passed by value, so mutating it here",
        '@xs: array<int>',
        '_ = xs',
    ),
    (
        '13_byval_dict_write',
        'set_k = (m: dict<string int>):> void => {\n    m["k"] = 1\n}\nd: dict<string int> = []\nset_k(d)\n',
        "parameter 'm' is passed by value, so mutating it here",
        '@m: dict<string int>',
        '_ = m',
    ),
    (
        '14_as_arith',
        'a = 1\nb = 2\nprintl(a + b as float64)\n',
        '`as` binds looser than `+`',
        'a + (b as float64)',
        '(a + b) as float64',
    ),
    (
        '15_shift_add_rhs',
        'n = 2\nprintl(1 << n + 1)\n',
        '`+` binds tighter than `<<`',
        '(1 << n) + 1',
        '1 << (n + 1)',
    ),
    (
        '15_shift_add_lhs',
        'n = 2\nprintl(n + 1 << 2)\n',
        '`+` binds tighter than `<<`',
        'n + (1 << 2)',
        '(n + 1) << 2',
    ),
    (
        '15_shr_sub_rhs',
        'x = 64\nn = 3\nprintl(x >> n - 1)\n',
        '`-` binds tighter than `>>`',
        '(x >> n) - 1',
        'x >> (n - 1)',
    ),
    (
        '16_discarded_final',
        'add = (a: int b: int) => {\n    a + b;\n}\nadd(1 2)\n',
        '`;` discards `a + b` here, so this unannotated function returns `void`',
        'a + b\n',
        ':>void =>',
    ),
    (
        'coalesce_ident_add',
        'x: int | none = none\nbase = 10\nprintl(x ?? base + 1)\n',
        'arithmetic binds more tightly than `??`',
        '(x ?? base) + 1',
        'x ?? (base + 1)',
    ),
]


@pytest.mark.parametrize('case_id,source,want_warn,_p,_s', HABIT_CASES, ids=[c[0] for c in HABIT_CASES])
def test_habit_warning_fires_silences_and_stays_warning_under_bulletproof(
    compiler, tmp_path, case_id, source, want_warn, _p, _s
):
    # 1. Default on: warning fires and check still succeeds.
    res = check_source(compiler, tmp_path, f'{case_id}.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert want_warn in res.stderr, res.stderr

    # 2. File-level `$no_habit_warnings` silences it completely.
    silenced = check_source(compiler, tmp_path, f'{case_id}_quiet.dewy', f'$no_habit_warnings\n{source}')
    assert silenced.returncode == 0, (silenced.stdout, silenced.stderr)
    assert want_warn not in silenced.stderr, silenced.stderr
    if case_id != '01_bang_assign':
        assert 'warning:' not in silenced.stderr, silenced.stderr

    # 3. Under `$bulletproof`, habit warnings MUST stay warnings (never errors).
    bp = check_source(compiler, tmp_path, f'{case_id}_bp.dewy', f'$bulletproof\n{source}')
    warn_lines = [line for line in bp.stderr.splitlines() if want_warn in line]
    assert warn_lines, bp.stderr
    assert all('warning:' in line and 'error:' not in line for line in warn_lines), warn_lines


def test_bulletproof_program_succeeds_with_habit_warnings(compiler, tmp_path):
    source = '''$bulletproof
main = ():> (void | OutOfMemory) & no panics => {
    mode = 0755
    mask = 0xFF ^ 0x0F
    xs = [0; 4]
    printl("{mode} {mask} {xs.length}")
}
'''
    res = run_source(compiler, tmp_path, 'bulletproof_ok.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert 'warning: leading zero in `0755`' in res.stderr, res.stderr
    assert 'warning: `0xFF ^ 0x0F` is exponentiation' in res.stderr, res.stderr
    assert 'warning: `[0; 4]` is a 2-element array' in res.stderr, res.stderr
    assert 'error:' not in res.stderr, res.stderr


def test_no_habit_warnings_block_scope_and_reenable(compiler, tmp_path):
    source = '''main = () => {
    a = 0755
    {
        $no_habit_warnings
        b = 0644
        {
            $no_habit_warnings = false
            c = 0600
            printl(c)
        }
        printl(b)
    }
    printl(a)
}
'''
    res = check_source(compiler, tmp_path, 'scoped.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert '0755' in res.stderr, res.stderr
    assert '0644' not in res.stderr, res.stderr
    assert '0600' in res.stderr, res.stderr


def test_idiomatic_controls_emit_zero_habit_warnings(compiler, tmp_path):
    source = '''add_one = (@xs: array<int>) => { xs.push(1) }
keep_copy = (xs: array<int>) => { xs.push(1); xs }
void_fn = (a: int b: int):> void => { a + b; }
explicit_discard = (a: int b: int) => { _ = a + b; }
side_effect = (a: int) => { printl(a); }

main = () => {
    z0 = 0
    z00 = 00
    dec = 0d755
    oct = 0o755
    n8 = 08
    p = 2 ^ 8
    x = 0xFF xor 0x0F
    u1: uint32 = 10
    u2: uint32 = 3
    u_pow = int(u1) ^ u2
    y = 3
    y = y ^ 2
    neg = -(-y)
    m1 = (-y) % 2
    m2 = -(y % 2)
    rep = fill(0 4)
    pair = [0 4]
    ok_range = "m" in? ["a".."z"]
    ok_char = 'm' in? ['a'..'z']
    ok_cmp = 1 <? 2 and 3 <? 4
    ok_bit = 1 <? (2 & 3) <? 4
    ok_as1 = (1 + 2) as float64
    ok_as2 = 1 + (2 as float64)
    ok_sh1 = (1 << 2) + 1
    ok_sh2 = 1 << (2 + 1)
    opt: int | none = none
    base = 10
    ok_c1 = (opt ?? base) + 1
    ok_c2 = opt ?? (base + 1)
    nums = [1 2]
    add_one(@nums)
    nums2 = keep_copy(nums)
    void_fn(1 2)
    explicit_discard(1 2)
    side_effect(1)
    printl("{z0} {z00} {dec} {oct} {n8} {p} {x} {u_pow} {y} {neg} {m1} {m2} {rep.length} {pair.length} {ok_range} {ok_char} {ok_cmp} {ok_bit} {ok_as1} {ok_as2} {ok_sh1} {ok_sh2} {ok_c1} {ok_c2} {nums2.length}")
}
'''
    res = run_source(compiler, tmp_path, 'controls.dewy', source)
    assert res.returncode == 0, (res.stdout, res.stderr)
    assert 'warning:' not in res.stderr, res.stderr


def test_habit_warnings_lsp_hover_and_dual_quickfixes(compiler, tmp_path, monkeypatch):
    """Real LSP session verifies diagnostics, hover text, and both quick fixes for every habit warning."""
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    root = tmp_path / 'lsp_project'
    root.mkdir()
    client = Client(compiler, root)
    try:
        for case_id, source, want_warn, want_primary, want_secondary in HABIT_CASES:
            file_path = root / f'{case_id}.dewy'
            file_path.write_text(source)
            uri = file_path.as_uri()
            diags = client.set_text(uri, source, 1)
            matching = [d for d in diags if want_warn in d.get('message', '')]
            assert matching, (case_id, diags)
            dg = matching[0]
            assert dg.get('severity') == 2, (case_id, dg)

            # Hover at the warning location MUST show the warning message.
            pos = dg['range']['start']
            hover = client.request('textDocument/hover', {
                'textDocument': {'uri': uri},
                'position': pos,
            })
            assert hover is not None, (case_id, 'hover returned null')
            hover_val = hover.get('contents', {}).get('value', '')
            assert want_warn in hover_val, (case_id, hover_val)

            # CodeAction MUST return BOTH primary (isPreferred: true) and secondary (isPreferred: false).
            actions = client.request('textDocument/codeAction', {
                'textDocument': {'uri': uri},
                'range': dg['range'],
                'context': {'diagnostics': [dg]},
            })
            assert actions and len(actions) >= 2, (case_id, actions)
            preferred = [a for a in actions if a.get('isPreferred') is True]
            secondary = [a for a in actions if a.get('isPreferred') is False]
            assert len(preferred) == 1, (case_id, actions)
            assert len(secondary) == 1, (case_id, actions)

            # Apply primary quick fix -> valid Dewy with 0 habit warnings.
            p_edits = preferred[0]['edit']['changes'][uri]
            fixed_primary = apply_text_edits(source, p_edits)
            assert want_primary in fixed_primary, (case_id, fixed_primary)
            # Note: #13 primary adds `@param` to header; callers also need `@arg`, so check
            # standalone #13 directly and every other case directly.
            if not case_id.startswith('13_') or case_id == '13_byval_array_standalone':
                chk_p = check_source(compiler, tmp_path, f'{case_id}_p.dewy', fixed_primary)
                assert chk_p.returncode == 0, (case_id, fixed_primary, chk_p.stderr)
                assert 'warning:' not in chk_p.stderr, (case_id, fixed_primary, chk_p.stderr)

            # Apply secondary (keep-meaning) quick fix -> valid Dewy with 0 habit warnings.
            s_edits = secondary[0]['edit']['changes'][uri]
            fixed_secondary = apply_text_edits(source, s_edits)
            assert want_secondary in fixed_secondary, (case_id, fixed_secondary)
            chk_s = check_source(compiler, tmp_path, f'{case_id}_s.dewy', fixed_secondary)
            assert chk_s.returncode == 0, (case_id, fixed_secondary, chk_s.stderr)
            assert want_warn not in chk_s.stderr, (case_id, fixed_secondary, chk_s.stderr)
            if case_id != '01_bang_assign':
                assert 'warning:' not in chk_s.stderr, (case_id, fixed_secondary, chk_s.stderr)
    finally:
        client.close()
