"""W4: demand-driven return and effect summaries."""

from pathlib import Path
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _run_dewy(compiler, tmp_path: Path, name: str, source: str, check_only: bool = False):
    src = tmp_path / f"{name}.dewy"
    src.write_text(source, encoding="utf-8")
    cmd = [compiler, "check", str(src)] if check_only else [compiler, str(src)]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=patience(30))


def _assert_unproved(r: subprocess.CompletedProcess):
    assert r.returncode != 0, "expected static check failure"
    assert (
        "cannot prove" in r.stderr
        or "not in bounds" in r.stderr
        or "bounds" in r.stderr
        or "dictionary" in r.stderr
    ), r.stderr


def test_w4_shape_through_return(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "shape_return",
        """\
make_grid = (lines:array<string>) => {
    let rows = lines.length
    $runtime_assert rows >? 0
    let cols = lines[0].length
    let grid = zeros<int64>(rows cols)
    loop r in [0..rows) {
        let row = lines[r].chars
        $runtime_assert row.length =? cols
        loop c in [0..cols) if row[c] =? '#' grid[r c] = 1
    }
    grid
}
main = () => {
    let grid = make_grid(["#." ".#"])
    let count = 0
    loop r in [0..grid.length[0]) loop c in [0..grid.length[1]) if grid[r c] =? 1 count += 1
    printl(count)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "2"


def test_w4_shape_through_return_mismatched_rank_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "shape_return_bad",
        """\
make_grid = (flag:bool) => {
    if flag return zeros<int64>(2 3)
    zeros<int64>(2 3 4)
}
main = () => {
    let grid = make_grid(true)
    printl(grid.length[1])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_result_range_mod(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "result_range_mod",
        """\
wrap = (i:int n:int<(>? 0)>):>int => i % n
main = () => {
    let xs = [10 20 30 40]
    let k = wrap(-1 xs.length)
    printl(xs[k])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "40"


def test_w4_result_range_mod_wrong_length_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "result_range_mod_bad",
        """\
wrap = (i:int n:int<(>? 0)>):>int => i % n
main = () => {
    let xs = [10 20]
    let ys = [1 2 3 4]
    let k = wrap(5 ys.length)
    printl(xs[k])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_result_range_clamp_both_orders(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "result_range_clamp",
        """\
clamp_a = (i:int n:int):>int => min(max(i 0) n - 1)
clamp_b = (i:int n:int):>int => max(0 min(i n - 1))
main = () => {
    let xs = [10 20 30]
    let a = clamp_a(99 xs.length)
    let b = clamp_b(-5 xs.length)
    printl(xs[a] + xs[b])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "40"


def test_w4_result_range_clamp_empty_array_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "result_range_clamp_empty",
        """\
clamp_index = (i:int n:int):>int => min(max(i 0) n - 1)
pick = (xs:array<int> i:int):>int => xs[clamp_index(i xs.length)]
main = () => printl(pick([1] 0))
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_result_range_clamp_reversed_empty_array_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "result_range_clamp_rev_empty",
        """\
clamp_index = (i:int n:int):>int => max(0 min(i n - 1))
pick = (xs:array<int> i:int):>int => xs[clamp_index(i xs.length)]
main = () => printl(pick([1] 0))
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_place_parameter_exact_pushes(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "place_pushes",
        """\
store16 = (@out:array<int> v:int):>void => {
    out.push((v >> 8) & 0xff)
    out.push(v & 0xff)
}
main = () => {
    let buf:array<int> = []
    store16(@buf 0x0102)
    store16(@buf 0x0304)
    printl(buf[0] + buf[1] + buf[2] + buf[3])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "10"


def test_w4_place_parameter_conditional_push_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "place_pushes_cond",
        """\
maybe_push2 = (@out:array<int> flag:bool):>void => {
    out.push(1)
    if flag out.push(2)
}
main = () => {
    let buf:array<int> = []
    maybe_push2(@buf true)
    printl(buf[1])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_returned_record_bounds(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "returned_record_bounds",
        """\
Seat:type = [row:int64 col:int64]
find_free = (grid:array<int length=[r c]>):>Seat? => {
    loop row in [0..r) loop col in [0..c) {
        if grid[row col] =? 0 return Seat[row col]
    }
    none
}
main = () => {
    let grid = zeros<int>(4 8)
    let seat = find_free(grid)
    if seat is? none return
    grid[seat.row seat.col] = 9
    printl(grid[seat.row seat.col])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "9"


def test_w4_returned_record_wrong_grid_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "returned_record_bad",
        """\
Seat:type = [row:int64 col:int64]
find_free = (grid:array<int length=[r c]>):>Seat? => {
    loop row in [0..r) loop col in [0..c) {
        if grid[row col] =? 0 return Seat[row col]
    }
    none
}
main = () => {
    let a = zeros<int>(4 8)
    let b = zeros<int>(2 2)
    let seat = find_free(a)
    if seat is? none return
    b[seat.row seat.col] = 1
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_callee_inserts_key_and_preserves_prior(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "callee_inserts_key",
        """\
Bank:type = [
    accounts:dict<string int64> = []
    open = (owner:string):>void => { accounts[owner] = 0 }
]
add_key = (@m:dict<string int64> k:string):>void => { m[k] = 7 }
main = () => {
    let bank = Bank[]
    bank.open("alice")
    bank.open("carol")
    let direct:dict<string int64> = []
    direct["first"] = 1
    add_key(@direct "second")
    printl(bank.accounts["alice"] + bank.accounts["carol"] + direct["first"] + direct["second"])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "8"


def test_w4_callee_conditional_insert_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "callee_cond_insert",
        """\
maybe_open = (@m:dict<string int64> k:string flag:bool):>void => {
    if flag m[k] = 0
}
main = () => {
    let m:dict<string int64> = []
    maybe_open(@m "carol" true)
    printl(m["carol"])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_key_set_through_return(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "key_set_return",
        """\
dice = ():>dict<int int> => {
    let out:dict<int int> = []
    loop a in [1..6] loop b in [1..6] out[a + b] = (out.get(a + b) ?? 0) + 1
    out
}
main = () => {
    let d = dice
    printl(d[2] + d[7] + d[12])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "8"


def test_w4_key_set_through_return_out_of_range_fails(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "key_set_return_bad",
        """\
dice = ():>dict<int int> => {
    let out:dict<int int> = []
    loop a in [1..6] loop b in [1..6] out[a + b] = (out.get(a + b) ?? 0) + 1
    out
}
main = () => {
    let d = dice
    printl(d[13])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w4_exported_api_does_not_leak_body_summary(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "exported_boundary",
        """\
$export
clamp_pub = (i:int64 n:int64):>int64 => min(max(i 0) n - 1)
main = () => {
    let xs = [10 20 30]
    let k = clamp_pub(5 xs.length)
    printl(xs[k])
}
""",
        check_only=True,
    )
    _assert_unproved(r)
