"""CLI and LSP hover/diagnostics show note and help lines once without tentative err_notes leaks."""
# Covers compiler/witness_ops.dewy, compiler/exact_fact_transfer.dewy, compiler/directive_rules.dewy,
# compiler/pcheck_drive.dewy.
from collections import Counter
import os
from pathlib import Path
import platform
import subprocess
import sys

import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.waiting import patience


INDEX_LOOP_SRC = '''arrangements = (n:int k:int):>array<array<int>> => {
    if k =? 0 return [[]]
    let out:array<array<int>> = []
    loop rest in arrangements(n k-1) {
        loop i in 0..n-1 {
            if i not in? rest { let next = rest.copy; next.push(i); out.push(next) }
        }
    }
    return out
}

double = (x:int):>int => x * 2
inc = (x:int):>int => x + 1
square = (x:int):>int => x * x
neg = (x:int):>int => -x
half = (x:int):>int => x // 2

main = () => {
    fs = [@double @inc @square @neg @half]
    orders = arrangements(fs.length 4)
    printl'{orders.length} orders'
    loop order in orders {
        let v = 3
        loop i in order v = fs[i](v)
        printl'{order} -> {v}'
    }
}
'''

DOUBLE_I64_SRC = '''double = (x:int64):>int64 => x * 2
inc = (x:int64):>int64 => x + 1

main = () => {
    fs = [@double @inc]
    let v:int64 = 3
    loop f in fs v = f(v)
    printl(v)
}
'''


def _assert_no_duplicate_note_or_help(text: str):
    lines = [line.strip() for line in text.splitlines()
             if line.strip().startswith(('note:', 'help:'))]
    assert lines, text
    counts = Counter(lines)
    dups = {line: n for line, n in counts.items() if n > 1}
    assert not dups, f'duplicated diagnostic lines {dups}:\n{text}'


def _idle_diagnostics(client: Client, path: Path, src: str):
    diags = client.set_text(path.as_uri(), src, 1)
    if not [d for d in diags if d['severity'] == 1]:
        while True:
            msg = client.receive()
            if msg.get('method') == 'textDocument/publishDiagnostics':
                diags = msg['params']['diagnostics']
                break
    return [d for d in diags if d['severity'] == 1]


@pytest.mark.parametrize('name,src,headline', [
    ('index_loop.dewy', INDEX_LOOP_SRC, 'cannot prove index is in bounds: `fs[i]` needs `0 <=? i <? fs.length`'),
    ('double_i64.dewy', DOUBLE_I64_SRC, "cannot prove `x*2` fits in int64: it could be outside int64's range"),
])
def test_cli_and_lsp_hover_show_notes_and_help_once(tmp_path, name, src, headline):
    compiler = compiler_path()
    path = tmp_path / name
    path.write_text(src)

    res = subprocess.run([str(compiler), 'check', str(path)], text=True, capture_output=True, timeout=patience(60))
    assert res.returncode != 0
    combined = res.stdout + '\n' + res.stderr
    assert headline in combined, combined
    _assert_no_duplicate_note_or_help(combined)

    client = Client(compiler, tmp_path)
    try:
        errs = _idle_diagnostics(client, path, src)
        assert len(errs) == 1, errs
        assert headline in errs[0]['message'], errs[0]
        _assert_no_duplicate_note_or_help(errs[0]['message'])

        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': errs[0]['range']['start'],
        })
        assert hover is not None, errs[0]
        htext = hover['contents']['value']
        assert headline in htext, htext
        _assert_no_duplicate_note_or_help(htext)
    finally:
        client.close()


def _error_lines(text: str) -> list[str]:
    return [line.split(': error: ', 1)[1] for line in text.splitlines() if ': error: ' in line]


@pytest.mark.skipif(
    not sys.platform.startswith('linux') or platform.machine().lower() not in ('x86_64', 'amd64'),
    reason='partitioned checking is x86-64 Linux only',
)
def test_partitioned_and_sequential_checks_report_the_same_errors(tmp_path):
    """A tentative proof pass (partitioned checking) leaves a failed store undecided, so the
    serial pass after it reports it as a sequential check does (exact_fact_transfer.dewy)."""
    compiler = compiler_path()
    names = []
    for k in range(4):
        fns = []
        for i in range(36):
            if k == 0 and i == 0:
                fns.append(
                    "f0_0=(xs:array<int64> order:array<int64> x:int64):>int64=>{\n"
                    "    let s:int64<overflow='wrap'> = 0\n"
                    "    loop idx in order s += xs[idx]\n"
                    "    if s =? 0 { return x * 2 }\n"
                    "    0\n"
                    "}"
                )
            else:
                fns.append(f"f{k}_{i}=(x:int64<overflow='wrap'>):>int64<overflow='wrap'>=>x+{i}")
        (tmp_path / f'm{k}.dewy').write_text('\n'.join(fns) + '\n')
        names.append([f'f{k}_{i}' for i in range(36)])
    lines = [f'from p"m{k}.dewy" import ({" ".join(n)})' for k, n in enumerate(names)]
    lines += [
        "let sum:int64<overflow='wrap'> = 0",
        'let arr:array<int64> = [1 2 3]',
        'let ord:array<int64> = [1]',
        "sum += int64<overflow='wrap'>(f0_0(arr ord 3))",
    ]
    lines += [f'sum += {n}({i})' for ns in names for i, n in enumerate(ns) if n != 'f0_0']
    lines += ['printl"{sum}"']
    main = tmp_path / 'main.dewy'
    main.write_text('\n'.join(lines) + '\n')

    def run(**extra):
        env = {**os.environ, 'DEWY_PAR_TIME': '1', **extra}
        res = subprocess.run([str(compiler), str(main)], text=True, capture_output=True, timeout=patience(60), env=env)
        assert res.returncode != 0
        return res.stdout + '\n' + res.stderr

    # (x is any int64, so `x * 2` can overflow: both obligations fail, in source order)
    expected = [
        'cannot prove index is in bounds: `xs[idx]` needs `0 <=? idx <? xs.length`',
        "cannot prove `x*2` fits in int64: it could be outside int64's range",
    ]
    sequential = run(DEWY_PCHECK='0')
    assert 'pcheck: ' not in sequential, sequential
    assert _error_lines(sequential) == expected, sequential
    _assert_no_duplicate_note_or_help(sequential)

    partitioned = run()
    if 'pcheck: ' not in partitioned:
        pytest.skip('partitioned checking did not run on this host (too few cores)')
    assert _error_lines(partitioned) == expected, partitioned
    _assert_no_duplicate_note_or_help(partitioned)
