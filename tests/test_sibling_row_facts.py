"""Sibling row facts across loop havoc when an indexed write cannot overlap a tracked element."""
from __future__ import annotations

import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _run_dewy(compiler, tmp_path: Path, name: str, source: str, *, check_only: bool = False):
    src = tmp_path / f"{name}.dewy"
    src.write_text(source, encoding="utf-8")
    if check_only:
        return subprocess.run(
            [compiler, "check", str(src)],
            text=True,
            capture_output=True,
            timeout=patience(60),
        )
    out = tmp_path / name
    built = subprocess.run(
        [compiler, "build", str(src), "-o", str(out)],
        text=True,
        capture_output=True,
        timeout=patience(60),
    )
    if built.returncode != 0:
        return built
    return subprocess.run(
        [str(out)],
        text=True,
        capture_output=True,
        timeout=patience(30),
    )


def test_sibling_row_push_preserves_other_rows(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "f06_nested_push",
        """\
fast = [[1 2] [3]]
loop i in [0..2) {
    moved = fast[0][..1)
    loop c in moved fast[1].push(c)
}
printl(fast)
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "[[1 2] [3 1 1]]"

    r_range = _run_dewy(
        compiler,
        tmp_path,
        "range_disjoint_push",
        """\
fast = [[1 2] [3] [4 5]]
loop i in [1..3) {
    fast[i].push(9)
}
printl(fast[0][1])
""",
    )
    assert r_range.returncode == 0, r_range.stderr
    assert r_range.stdout.strip() == "2"

    r_fixed = _run_dewy(
        compiler,
        tmp_path,
        "fixed_outer_push",
        """\
let fast: array<array<int> length=2> = [[1 2] [3]]
loop i in [0..2) {
    fast[1].push(i)
}
printl(fast[0][1])
""",
    )
    assert r_fixed.returncode == 0, r_fixed.stderr
    assert r_fixed.stdout.strip() == "2"


def test_overlapping_row_write_still_forgets(compiler, tmp_path: Path):
    r_same = _run_dewy(
        compiler,
        tmp_path,
        "same_row_clear",
        """\
fast = [[1 2] [3]]
loop i in [0..2) {
    fast[0].clear()
}
printl(fast[0][1])
""",
        check_only=True,
    )
    assert r_same.returncode != 0

    r_var = _run_dewy(
        compiler,
        tmp_path,
        "var_row_clear",
        """\
fast = [[1 2] [3]]
loop i in [0..2) {
    fast[i].clear()
}
printl(fast[0][1])
""",
        check_only=True,
    )
    assert r_var.returncode != 0

    r_mut = _run_dewy(
        compiler,
        tmp_path,
        "mut_idx_clear",
        """\
fast = [[1 2] [3]]
let k = 1
loop i in [0..2) {
    if k >=? 0 and k <? 2 { fast[k].clear() }
    k = 0
}
printl(fast[0][1])
""",
        check_only=True,
    )
    assert r_mut.returncode != 0

    r_fixed_two = _run_dewy(
        compiler,
        tmp_path,
        "fixed_two_writes",
        """\
let a: array<int length=2> = [10 20]
loop i in [0..2) {
    a[1] = 0
    a[0] = 0
}
printl(100 // a[0])
""",
        check_only=True,
    )
    assert r_fixed_two.returncode != 0
