"""W6: demand-driven inferred preconditions for non-exported helpers and lambdas."""

from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


def _run_dewy(compiler, tmp_path: Path, name: str, source: str, check_only: bool = False):
    src = tmp_path / f"{name}.dewy"
    src.write_text(source, encoding="utf-8")
    cmd = [compiler, "check", str(src)] if check_only else [compiler, str(src)]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=patience(30))


def _hover(client: Client, uri: str, text: str, needle: str) -> str:
    index = text.index(needle)
    line = text.count("\n", 0, index)
    column = index - (text.rfind("\n", 0, index) + 1)
    result = client.request(
        "textDocument/hover",
        {"textDocument": {"uri": uri}, "position": {"line": line, "character": column}},
    )
    return str(result["contents"]["value"]) if result else ""


def test_w6_1d_helper_positive_and_callsite_error(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_1d_ok",
        """\
second = (xs:array<int>) => xs[1]
main = () => printl(second([4 5 6]))
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "5"

    bad = _run_dewy(
        compiler,
        tmp_path,
        "precond_1d_bad",
        """\
second = (xs:array<int>) => xs[1]
main = () => printl(second([4]))
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert ":2:" in bad.stderr, bad.stderr
    assert "precondition" in bad.stderr and "second" in bad.stderr, bad.stderr
    assert "line 1" in bad.stderr or ":1:" in bad.stderr, bad.stderr


def test_w6_lambda_capture_positive_and_callsite_error(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_cap_ok",
        """\
main = () => {
    let xs = [4 5 6]
    let get = (i:int) => xs[i]
    let sum = 0
    loop i in [0..xs.length) sum += get(i)
    printl(sum)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "15"

    dyn = _run_dewy(
        compiler,
        tmp_path,
        "precond_cap_dyn",
        """\
sum_all = (xs:array<int>):>int => {
    let get = (i:int) => xs[i]
    let total = 0
    loop i in [0..xs.length) total += get(i)
    total
}
main = () => printl(sum_all([10 20 30]))
""",
    )
    assert dyn.returncode == 0, dyn.stderr
    assert dyn.stdout.strip() == "60"

    bad = _run_dewy(
        compiler,
        tmp_path,
        "precond_cap_bad",
        """\
main = () => {
    let xs = [4 5 6]
    let get = (i:int) => xs[i]
    printl(get(5))
}
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert ":4:" in bad.stderr, bad.stderr
    assert "precondition" in bad.stderr and "get" in bad.stderr, bad.stderr
    assert "line 3" in bad.stderr or ":3:" in bad.stderr, bad.stderr


def test_w6_grid_helper_positive_and_callsite_error(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_grid_ok",
        """\
at = (g:array<int64 length=[h w]> r:int c:int) => g[r c]
main = () => {
    let grid = zeros<int64>(3 3)
    grid[1 2] = 42
    let total = 0
    loop r in [0..3) loop c in [0..3) total += at(grid r c)
    printl(total)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "42"

    bad = _run_dewy(
        compiler,
        tmp_path,
        "precond_grid_bad",
        """\
at = (g:array<int64 length=[h w]> r:int c:int) => g[r c]
main = () => {
    let grid = zeros<int64>(3 3)
    printl(at(grid 5 1))
}
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert ":4:" in bad.stderr, bad.stderr
    assert "precondition" in bad.stderr and "at" in bad.stderr, bad.stderr
    assert "line 1" in bad.stderr or ":1:" in bad.stderr, bad.stderr


def test_w6_captured_grid_lambda(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_cap_grid",
        """\
main = () => {
    let grid = zeros<int64>(2 3)
    grid[1 2] = 7
    let cell = (r:int c:int) => grid[r c]
    let total = 0
    loop r in [0..2) loop c in [0..3) total += cell(r c)
    printl(total)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "7"


def test_w6_divisor_and_map_key_preconditions(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_div_map_ok",
        """\
div_by = (a:int b:int) => a // b
lookup = (m:dict<string int> k:string) => m[k]
main = () => {
    let m:dict<string int> = []
    m["x"] = 12
    printl(div_by(lookup(m "x") 3))
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "4"

    bad_div = _run_dewy(
        compiler,
        tmp_path,
        "precond_div_bad",
        """\
div_by = (a:int b:int) => a // b
main = () => printl(div_by(10 0))
""",
        check_only=True,
    )
    assert bad_div.returncode != 0
    assert ":2:" in bad_div.stderr and "div_by" in bad_div.stderr, bad_div.stderr

    bad_map = _run_dewy(
        compiler,
        tmp_path,
        "precond_map_bad",
        """\
lookup = (m:dict<string int> k:string) => m[k]
main = () => {
    let m:dict<string int> = []
    printl(lookup(m "missing"))
}
""",
        check_only=True,
    )
    assert bad_map.returncode != 0
    assert ":4:" in bad_map.stderr and "lookup" in bad_map.stderr, bad_map.stderr


def test_w6_transitive_helpers(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_trans_ok",
        """\
inner = (xs:array<int> i:int) => xs[i]
outer = (xs:array<int> i:int) => inner(xs i)
main = () => {
    let xs = [10 20 30]
    printl(outer(xs 2))
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "30"


def test_w6_exported_api_never_infers_precondition(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_export_bad",
        """\
$export
div_pub = (a:int64 b:int64):>int64 => a // b
main = () => printl(div_pub(10 2))
""",
        check_only=True,
    )
    assert r.returncode != 0
    assert ":2:" in r.stderr, r.stderr
    assert "precondition" not in r.stderr, r.stderr


def test_w6_escaping_helper_never_infers_precondition(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_escape_bad",
        """\
second = (xs:array<int>) => xs[1]
apply = (f:(array<int>:>int) xs:array<int>) => f(xs)
main = () => printl(apply(second [4 5 6]))
""",
        check_only=True,
    )
    assert r.returncode != 0
    assert ":1:" in r.stderr, r.stderr
    assert "precondition" not in r.stderr, r.stderr


def test_w6_unused_helper_still_checked(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_unused_bad",
        """\
second = (xs:array<int>) => xs[1]
main = () => {}
""",
        check_only=True,
    )
    assert r.returncode != 0
    assert ":1:" in r.stderr, r.stderr


def test_w6_mutated_dynamic_capture_not_lifted(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_mut_cap_bad",
        """\
run_it = (a:array<int>):>int => {
    let ys = a
    let get = (i:int) => ys[i]
    ys.push(9)
    if ys.length >? 0 return get(0)
    0
}
main = () => printl(run_it([4 5]))
""",
        check_only=True,
    )
    assert r.returncode != 0
    assert "cannot prove" in r.stderr, r.stderr


def test_w6_hover_shows_inferred_requires(compiler, tmp_path: Path):
    text = """\
second = (xs:array<int>) => xs[1]
at = (g:array<int64 length=[h w]> r:int c:int) => g[r c]
main = () => {
    let xs = [4 5 6]
    let get = (i:int) => xs[i]
    let grid = zeros<int64>(3 3)
    printl(second(xs) + get(0) + at(grid 1 2))
}
"""
    src = tmp_path / "hover_precond.dewy"
    src.write_text(text, encoding="utf-8")
    uri = src.as_uri()
    client = Client(compiler, tmp_path)
    try:
        diagnostics = client.set_text(uri, text, 1)
        assert not [d for d in diagnostics if d["severity"] == 1], diagnostics
        import time
        # Wait past the LSP's 300ms quiet interval so idle lowering settles facts & preconditions.
        time.sleep(0.7)
        h_second = _hover(client, uri, text, "second")
        h_at = _hover(client, uri, text, "at")
        h_get = _hover(client, uri, text, "get =")
    finally:
        client.close()
    assert "requires" in h_second and "1 <? xs.length" in h_second, h_second
    assert "requires" in h_at and "r <? g.length[0]" in h_at and "c <? g.length[1]" in h_at, h_at
    assert "requires" in h_get and "0 <=? i" in h_get and "i <? xs.length" in h_get, h_get


def test_w6_early_return_guard_not_overconstrained(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "precond_early_exit",
        """\
pick = (xs:array<int> i:int skip:bool):>int => {
    if skip return 0
    xs[i]
}
main = () => printl(pick([] 5 true))
""",
        check_only=True,
    )
    assert r.returncode != 0
    assert ":3:" in r.stderr and "cannot prove index is in bounds" in r.stderr, r.stderr
    assert "precondition" not in r.stderr, r.stderr
