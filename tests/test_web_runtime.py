"""Browser-mode behavior of lib/web/runtime.js exercised on real wasm HTML pages."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support import Scripts, compiler  # noqa: F401 (fixture)
from tests.waiting import patience

BROWSER_HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');

const scriptPath = process.argv[2];
const search = process.argv[3] || '';
const clockStepMs = Number(process.argv[4] || '0');
const code = fs.readFileSync(scriptPath, 'utf8');

let fakeNow = 0;
const perfObj = clockStepMs > 0
  ? { now() { fakeNow += clockStepMs; return fakeNow; } }
  : performance;

const logDivs = [];
const consoleLogs = [];
const consoleErrors = [];
let loadingRemoved = false;

const logEl = {
  style: {},
  children: logDivs,
  appendChild(d) { logDivs.push(d); },
};
const loadingEl = {
  remove() { loadingRemoved = true; },
};
const canvasEl = {
  style: {},
  addEventListener() {},
  getBoundingClientRect() { return { left: 0, top: 0, width: 0, height: 0 }; },
  getContext() { return null; },
  focus() {},
};

const listeners = new Map();
const win = {
  addEventListener(name, fn) {
    if (!listeners.has(name)) listeners.set(name, []);
    listeners.get(name).push(fn);
  },
  innerWidth: 800,
  innerHeight: 600,
  devicePixelRatio: 1,
};
const doc = {
  getElementById(id) {
    if (id === 'log') return logEl;
    if (id === 'dewy-loading') return loadingEl;
    if (id === 'dewy-canvas') return canvasEl;
    return null;
  },
  createElement(tag) {
    return { tag, style: {}, textContent: '' };
  },
  addEventListener() {},
};

const intervals = [];
const sandbox = {
  window: win,
  document: doc,
  location: { origin: 'http://127.0.0.1', pathname: '/app.html', protocol: 'http:', search },
  console: {
    log: (...xs) => consoleLogs.push(xs.map(String).join(' ')),
    error: (...xs) => consoleErrors.push(xs.map(String).join(' ')),
    warn: (...xs) => consoleErrors.push(xs.map(String).join(' ')),
  },
  TextDecoder,
  TextEncoder,
  URL,
  URLSearchParams,
  Uint8Array,
  Int32Array,
  Float32Array,
  ArrayBuffer,
  BigInt,
  WebAssembly,
  atob,
  btoa,
  crypto,
  performance: perfObj,
  Intl,
  setTimeout,
  clearTimeout,
  setInterval(fn, ms) {
    const id = setInterval(fn, ms);
    intervals.push(id);
    return id;
  },
  clearInterval,
};
sandbox.globalThis = sandbox;
sandbox.self = sandbox;

const ctx = vm.createContext(sandbox);
vm.runInContext(code, ctx, { filename: scriptPath });
for (const fn of listeners.get('load') || []) fn();
for (const id of intervals) clearInterval(id);

const exitCode = vm.runInContext('dewy.exitCode', ctx);
const divs = logDivs.map(d => ({ text: d.textContent, color: d.style.color || '' }));
process.stdout.write(JSON.stringify({
  exitCode,
  loadingRemoved,
  divs,
  consoleLogs,
  consoleErrors,
}));
"""


def build_and_run_browser(
    compiler, tmp_path: Path, source: str, *, release: bool = False, search: str = '', clock_step_ms: int = 0
) -> dict:
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node is needed to execute the generated web runner')
    tmp_path.mkdir(parents=True, exist_ok=True)
    src = tmp_path / 'prog.dewy'
    src.write_text(source)
    out = tmp_path / 'prog'
    flags = ['--release'] if release else []
    built = subprocess.run(
        [compiler, 'build', str(src), '-o', str(out), '--target', 'wasm32', *flags],
        capture_output=True, text=True, timeout=patience(120), check=False,
    )
    assert built.returncode == 0, built.stdout + built.stderr
    page = out.with_suffix('.html')
    scripts = Scripts()
    scripts.feed(page.read_text())
    script_file = tmp_path / 'prog.js'
    script_file.write_text('\n'.join(scripts.parts))
    harness = tmp_path / 'harness.cjs'
    harness.write_text(BROWSER_HARNESS)
    ran = subprocess.run(
        [node, str(harness), str(script_file), search, str(clock_step_ms)],
        capture_output=True, text=True, timeout=patience(60), check=False,
    )
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)


def test_browser_exit_zero_and_normal_return(compiler, tmp_path):
    res = build_and_run_browser(compiler, tmp_path / 'normal', 'main = ():>void => printl("ok")\n')
    assert res['exitCode'] == 0
    assert res['loadingRemoved'] is True
    assert res['divs'] == [{'text': 'ok', 'color': ''}]
    assert res['consoleErrors'] == []

    res0 = build_and_run_browser(
        compiler, tmp_path / 'zero',
        'main = ():>void => { printl("before") exit(0) printl("after") }\n',
    )
    assert res0['exitCode'] == 0
    assert res0['divs'] == [{'text': 'before', 'color': ''}]
    assert res0['consoleErrors'] == []


def test_browser_nonzero_exit_reports_code(compiler, tmp_path):
    res = build_and_run_browser(
        compiler, tmp_path / 'nz',
        'main = ():>void => { print("partial") exit(42) printl("after") }\n',
    )
    assert res['exitCode'] == 42
    assert res['divs'] == [
        {'text': 'partial', 'color': ''},
        {'text': 'exited with code 42', 'color': '#f77'},
    ]
    assert res['consoleErrors'] == ['exited with code 42']

    res101 = build_and_run_browser(
        compiler, tmp_path / 'nz101',
        'main = ():>void => { exit(101) }\n',
    )
    assert res101['exitCode'] == 101
    assert res101['divs'] == [{'text': 'exited with code 101', 'color': '#f77'}]
    assert res101['consoleErrors'] == ['exited with code 101']


def test_browser_panic_does_not_duplicate_exit_line(compiler, tmp_path):
    res = build_and_run_browser(
        compiler, tmp_path / 'panic',
        'main = ():>void => { panic("kaboom") }\n',
    )
    assert res['exitCode'] == 101
    assert any(d['text'] == 'panic: kaboom' and d['color'] == '#f77' for d in res['divs'])
    assert not any('exited with code' in d['text'] for d in res['divs'])


def test_browser_trace_collapses_recursive_frames(compiler, tmp_path):
    res = build_and_run_browser(
        compiler, tmp_path / 'rec',
        'recurse = (n:int):>int => {\n'
        '    if n <=? 0 { panic("bottom") }\n'
        '    recurse(n - 1) + 1\n'
        '}\n'
        'outer = (n:int):>int => recurse(n) * 2\n'
        'main = ():>void => { printl(outer(30)) }\n',
    )
    assert res['exitCode'] == 101
    texts = [d['text'] for d in res['divs']]
    assert texts[0] == 'panic: bottom'
    assert texts[1] == '    in recurse (prog.dewy:2)'
    assert texts[2] == '    called from recurse (prog.dewy:3) (30 times)'
    assert texts[3] == '    called from outer (prog.dewy:5)'
    assert texts[4] == '    called from main (prog.dewy:6)'
    assert not any('... and more' in t for t in texts)


def test_browser_trace_cap_after_collapsing(compiler, tmp_path):
    # 26 distinct functions in a chain, with one recursive run in the middle:
    # the recursive run collapses to 1 slot, and the 24-frame cap trims the rest.
    lines = ['f0 = (n:int):>int => { if n <=? 0 { panic("chain") } f0(n - 1) + 1 }']
    for i in range(1, 26):
        lines.append(f'f{i} = (n:int):>int => f{i - 1}(n) + {i}')
    lines.append('main = ():>void => { printl(f25(10)) }')
    res = build_and_run_browser(compiler, tmp_path / 'cap', '\n'.join(lines) + '\n')
    assert res['exitCode'] == 101
    texts = [d['text'] for d in res['divs']]
    assert texts[0] == 'panic: chain'
    assert texts[1] == '    in f0 (prog.dewy:1)'
    assert texts[2] == '    called from f0 (prog.dewy:1) (10 times)'
    assert texts[-1] == '    ... and more'
    # 1 panic line + 24 frame lines + 1 "... and more" line = 26 lines
    assert len(texts) == 26


def test_browser_watchdog_allows_progress_and_stops_hangs(compiler, tmp_path):
    # Virtual clock advances 2000 ms per performance.now() call so 3 watchdog checks
    # without progress cross the 5000 ms threshold immediately, without sleeping.
    # 1) Pure infinite loop is still caught.
    stuck = build_and_run_browser(
        compiler, tmp_path / 'stuck',
        'main = ():>void => {\n'
        '    let x:int64<overflow=\'wrap\'> = 0\n'
        '    loop true { x += 1 }\n'
        '    printl(x)\n'
        '}\n',
        clock_step_ms=2000,
    )
    assert stuck['exitCode'] == 101
    assert any('5 seconds without stopping' in d['text'] for d in stuck['divs'])

    # 2) Long loop printing periodic progress survives past 5 virtual seconds.
    prog_print = build_and_run_browser(
        compiler, tmp_path / 'prog_print',
        'main = ():>void => {\n'
        '    let acc:int64<overflow=\'wrap\'> = 0\n'
        '    loop step in [0..6) {\n'
        '        loop i in [0..1_200_000) { acc += i }\n'
        '        printl"step={step}"\n'
        '    }\n'
        '    printl"done={acc >? 0}"\n'
        '}\n',
        clock_step_ms=2000,
    )
    assert prog_print['exitCode'] == 0
    assert prog_print['divs'][-1] == {'text': 'done=true', 'color': ''}

    # 3) Long loop growing wasm memory survives past 5 virtual seconds.
    prog_grow = build_and_run_browser(
        compiler, tmp_path / 'prog_grow',
        'main = ():>void => {\n'
        '    let chunks:array<array<uint8>> = []\n'
        '    loop step in [0..6) {\n'
        '        let b:array<uint8> = fill(uint8(step) 1_200_000)\n'
        '        chunks.push(b)\n'
        '    }\n'
        '    printl"chunks={chunks.length}"\n'
        '}\n',
        clock_step_ms=2000,
    )
    assert prog_grow['exitCode'] == 0
    assert prog_grow['divs'] == [{'text': 'chunks=6', 'color': ''}]

    # 4) Infinite printing loop still hits the write-reset cap and stops.
    spam = build_and_run_browser(
        compiler, tmp_path / 'spam',
        'main = ():>void => {\n'
        '    let i:int64<overflow=\'wrap\'> = 0\n'
        '    loop true {\n'
        '        i += 1\n'
        '        if (i & 262143) =? 0 { printl(i) }\n'
        '    }\n'
        '}\n',
        clock_step_ms=2000,
    )
    assert spam['exitCode'] == 101
    assert any('5 seconds without stopping' in d['text'] for d in spam['divs'])


def test_browser_simple_recursive_function_reaches_11k_frames(compiler, tmp_path):
    res = build_and_run_browser(
        compiler, tmp_path / 'depth',
        'rec = (n:int64<overflow=\'wrap\'>):>int64<overflow=\'wrap\'> => {\n'
        '    if n <=? 0 { return 0 }\n'
        '    rec(n - 1) + 1\n'
        '}\n'
        'main = ():>void => printl"depth={rec(11000)}"\n',
    )
    assert res['exitCode'] == 0
    assert res['divs'] == [{'text': 'depth=11000', 'color': ''}]
