"""W5: bool variables and predicate helpers pass facts to the branch."""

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
    assert "cannot prove" in r.stderr or "not in bounds" in r.stderr, r.stderr


def test_w5_bool_variable_compound_implication(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "bool_var_or",
        """\
arg_of = (words:array<string> op:string):>string => {
    let has_arg = op =? "push" or op =? "jmp"
    if has_arg and words.length not=? 2 return ""
    if has_arg return words[1]
    ""
}
main = () => printl(arg_of(["push" "5"] "push"))
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "5"


def test_w5_bool_variable_chained_comparison(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "bool_var_chain",
        """\
pick = (xs:array<int> i:int):>int => {
    let ok = 0 <=? i <? xs.length
    if not ok return -1
    xs[i]
}
main = () => printl(pick([10 20 30] 1))
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "20"


def test_w5_bool_variable_reassignment_kills_stale_fact(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "bool_var_reassigned",
        """\
bad = (words:array<string> op:string):>string => {
    let has_arg = op =? "push" or op =? "jmp"
    if has_arg and words.length not=? 2 return ""
    has_arg = true
    if has_arg return words[1]
    ""
}
main = () => printl(bad([] "nop"))
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w5_predicate_function_nd_shape_and_rows_cols(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "pred_nd_shape",
        """\
in_bounds = (g:array<int64 length=[h w]> r:int c:int) => 0 <=? r <? h and 0 <=? c <? w
in_bounds_rc = (g:array<int64 length=[_ _]> r:int c:int) => 0 <=? r <? rows(g) and 0 <=? c <? cols(g)
main = () => {
    grid = zeros<int64>(4 4)
    r = 2
    c = 3
    if in_bounds(grid r c) printl(grid[r c])
    if in_bounds_rc(grid r c) printl(grid[r c])
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines() == ["0", "0"]


def test_w5_predicate_lambda_captures(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "pred_lambda",
        """\
main = () => {
    rows = 4
    cols = 4
    grid = zeros<int64>(rows cols)
    in_bounds = (r:int c:int) => 0 <=? r <? rows and 0 <=? c <? cols
    let total = 0
    loop r in [0..rows) {
        loop c in [0..cols) {
            if in_bounds(r + 1 c) { total += grid[r + 1 c] }
        }
    }
    printl(total)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "0"


def test_w5_predicate_lambda_mutable_capture_rejected(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "pred_lambda_mut_cap",
        """\
main = () => {
    let n = 4
    xs = zeros<int64>(4)
    ok = (i:int) => 0 <=? i <? n
    n = 100
    if ok(50) printl(xs[50])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w5_predicate_dict_membership_one_way(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "pred_dict",
        """\
Book:type = [title:string stock:int]
available = (books:dict<string Book> isbn:string):>bool => {
    let b = books.get(isbn)
    if b is? none return false
    return b.stock >? 0
}
available_rev = (isbn:string books:dict<string Book>):>bool => {
    let b = books.get(isbn)
    if b is? none return false
    return b.stock >? 0
}
has_items = (m:dict<string array<int>> k:string):>bool => {
    let xs = m.get(k)
    if xs is? none return false
    return xs.length >? 0
}
main = () => {
    let books:dict<string Book> = dict<string Book>()
    books["978-0-13"] = Book("Dune" 3)
    let isbn = "978-0-13"
    if available(books isbn) printl(books[isbn].title)
    if not available_rev(isbn books) return
    printl(books[isbn].title)
    let m:dict<string array<int>> = dict<string array<int>>()
    m["a"] = [1 2]
    let k = "a"
    if has_items(m k) printl(m[k].length)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines() == ["Dune", "Dune", "2"]


def test_w5_predicate_dict_false_branch_not_assumed(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "pred_dict_false_branch",
        """\
Book:type = [title:string stock:int]
available = (books:dict<string Book> isbn:string):>bool => {
    let b = books.get(isbn)
    if b is? none return false
    return b.stock >? 0
}
main = () => {
    let books:dict<string Book> = dict<string Book>()
    books["978-0-13"] = Book("Dune" 0)
    let isbn = "978-0-13"
    let xs = [1 2]
    if available(books isbn) {
        printl(books[isbn].title)
    } else {
        # books[isbn] exists with stock 0, so else branch IS reachable!
        printl(xs[99])
    }
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w5_predicate_impure_tail_rejected(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "pred_impure",
        """\
let g_count = 0
impure_has = (books:dict<string int> k:string):>bool => {
    let b = books.get(k)
    if b is? none return false
    g_count += 1
    return b >? 0
}
main = () => {
    let books:dict<string int> = dict<string int>()
    let k = "a"
    if impure_has(books k) printl(books[k])
}
""",
        check_only=True,
    )
    _assert_unproved(r)


def test_w5_negated_fact_either_soundness(compiler, tmp_path: Path):
    bad = _run_dewy(
        compiler,
        tmp_path,
        "neg_either_bad",
        """\
f = (xs:array<int> a:bool):>int => {
    if a and xs.length =? 2 return 0
    if a return xs[1]
    0
}
main = () => printl(f([] true))
""",
        check_only=True,
    )
    _assert_unproved(bad)
