"""Ordinary runner paths like `p"inputs/{day}.txt"` stay quiet in safe_path_walk when `day`
cannot escape its base, while text from `argv`, containing `..`, or starting with an absolute
segment still warns (and shows in LSP diagnostics/hover)."""
import os
import re
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience

UNTRUSTED = 'may escape its base'

QUIET_RUNNER = '''format_day = (n:int):>string => if n <? 10 "0{n}" else "{n}"
add_tag = (d:string):>string => "day_{d}"
guard_exit = (argv:array<string>):>void => {
    let day = argv.get(1) ?? "01"
    if not (day in? ["01" "02" "03"]) { return }
    printl(p"inputs/{day}.txt".exists)
}
main = (argv:array<string>):>void => {
    loop day in ["01" "02" "03"] {
        printl(p"inputs/{day}.txt".exists)
    }
    let days = ["01" "02" "03"]
    loop i in [0..days.length) {
        let day = days[i]
        printl(p"inputs/{day}.txt".exists)
    }
    let picked = days.get(1) ?? "01"
    printl(p"inputs/{picked}.txt".exists)
    let n = 5
    let d_fn = format_day(n)
    printl(p"inputs/{d_fn}.txt".exists)
    let d_tag = add_tag("01")
    printl(p"inputs/{d_tag}.txt".exists)
    let d_pad = "{n}".pad_start(2 "0")
    printl(p"inputs/{d_pad}.txt".exists)
    let d_match = match n {
        <1> => "01"
        _ => "02"
    }
    printl(p"inputs/{d_match}.txt".exists)
    loop d in "01,02,03".split"," {
        printl(p"inputs/{d}.txt".exists)
    }
    let d_join = ["0" "{n}"].join
    printl(p"inputs/{d_join}.txt".exists)
    let d_mut = "01"
    if n >? 3 { d_mut = "02" }
    printl(p"inputs/{d_mut}.txt".exists)
    let built:array<string> = []
    loop k in [1..4] { built.push(format_day(k)) }
    loop d in built {
        printl(p"inputs/{d}.txt".exists)
    }
    let mapped = [1 2 3].map(k => "{k}".pad_start(2 "0"))
    loop d in mapped {
        printl(p"inputs/{d}.txt".exists)
    }
    let cfg = [year=2024 day="01"]
    printl(p"inputs/{cfg.year}/{cfg.day}.txt".exists)
    let sub = "2024/day01"
    printl(p"inputs/{sub}.txt".exists)
    let prefix = if n >? 3 "sample_" else ""
    printl(p"inputs/{prefix}{d_pad}.txt".exists)
    let pairs = [["01" "a"] ["02" "b"]]
    loop [d t] in pairs {
        printl(p"inputs/{d}_{t}.txt".exists)
    }
    let d_clean = "{n}".trim.lower
    printl(p"inputs/{d_clean}.txt".exists)
    let d_in = argv.get(1) ?? "01"
    if d_in in? ["01" "02" "03"] {
        printl(p"inputs/{d_in}.txt".exists)
    }
    guard_exit(argv)
}
'''

WARN_ESCAPES = '''mutate = (@xs:array<string>):>void => xs.push("../secret")
read_day = (day:string):>bool => p"inputs/{day}.txt".exists
add_tag = (d:string):>string => "day_{d}"
main = (argv:array<string>):>void => {
    if argv.length =? 0 { return }
    let from_argv = argv.get(1) ?? "01"
    printl(p"inputs/{from_argv}.txt".exists)
    let bad_rel = "../secret"
    printl(p"inputs/{bad_rel}.txt".exists)
    let bad_abs = "/etc/passwd"
    printl(p"inputs/{bad_abs}".exists)
    loop bad_el in ["01" "../secret"] {
        printl(p"inputs/{bad_el}.txt".exists)
    }
    let mut_day = "01"
    loop i in [0..2) {
        let f = p"inputs/{mut_day}.txt"
        printl(f.exists)
        mut_day = argv[0]
    }
    let mut_arr:array<string> = ["01"]
    loop i in [0..2) {
        loop d in mut_arr { printl(p"inputs/{d}.txt".exists) }
        mut_arr.push(argv[0])
    }
    let passed = ["01" "02"]
    mutate(@passed)
    loop d in passed { printl(p"inputs/{d}.txt".exists) }
    let bad_pad = "{5}".pad_start(2 "../")
    printl(p"inputs/{bad_pad}.txt".exists)
    let bad_map = argv.map(x => "{x}".pad_start(2 "0"))
    loop d in bad_map { printl(p"inputs/{d}.txt".exists) }
    let bad_tag = add_tag(argv[0])
    printl(p"inputs/{bad_tag}.txt".exists)
    printl(read_day("../secret"))
}
'''

LSP_SAMPLE = '''main = (argv:array<string>):>void => {
    loop day in ["01" "02"] {
        printl(p"inputs/{day}.txt".exists)
    }
    let bad = "../secret"
    let f = p"inputs/{bad}.txt"
    printl(f.exists)
    let arg_day = argv.get(1) ?? "01"
    let g = p"inputs/{arg_day}.txt"
    printl(g.exists)
}
'''


def warnings_of(compiler, path):  # noqa: F811
    checked = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                             timeout=patience(60), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    return [line for line in checked.stderr.splitlines() if UNTRUSTED in line]


def lines_of(found):
    return sorted(int(re.search(r'\.dewy:(\d+):\d+: ', line).group(1)) for line in found)


def test_runner_paths_stay_quiet(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'quiet.dewy'
    source.write_text(QUIET_RUNNER)
    assert warnings_of(compiler, source) == []


def test_escaping_runner_paths_still_warn(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'warn.dewy'
    source.write_text(WARN_ESCAPES)
    found = warnings_of(compiler, source)
    assert lines_of(found) == [2, 7, 9, 11, 13, 18, 23, 28, 30, 32, 34], found


def test_runner_paths_lsp_diagnostics_and_hover(tmp_path):
    value = os.environ.get('DEWY_CORE_COMPILER')
    if not value:
        pytest.skip('set DEWY_CORE_COMPILER for the editor checks')
    source = tmp_path / 'main.dewy'
    source.write_text('main=():>void=>exit(0)')
    client = Client(Path(value).resolve(strict=True), tmp_path)
    try:
        diagnostics = client.set_text(source.as_uri(), LSP_SAMPLE, 1)
        warns = [d for d in diagnostics if d['severity'] == 2 and UNTRUSTED in d['message']]
        warn_lines = sorted(d['range']['start']['line'] for d in warns)
        assert warn_lines == [6, 9], diagnostics
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': source.as_uri()},
            'position': {'line': 6, 'character': 11},
        })
        assert hover is not None and 'Path' in hover['contents']['value'], hover
    finally:
        client.close()
