"""W13 facts about every element: validation loops, written element domain,
lockstep dict/queue and worklist membership, dict value nonemptiness, and
lockstep record field growth across helper calls.
"""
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


def test_w13_forall_validation_loops(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "forall_rows",
        """\
check_grid = (lines:array<string>):>int => {
    cols = if lines.length >? 0 lines[0].length else 0
    loop l in lines if l.length not=? cols return -1
    let total = 0
    loop r in [0..lines.length) {
        cs = lines[r].chars
        loop c in [0..cols) total += cs[c].length
    }
    total
}
check_indices = (xs:array<int64> table:array<int>):>int => {
    loop x in xs if x <? 0 or x >=? table.length return -1
    let sum = 0
    loop i in [0..xs.length) sum += table[xs[i]]
    sum
}
main = () => printl("{check_grid(['ab' 'cd' 'ef'])} {check_indices([0 2 1] [10 20 30])}")
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "6 60"

    # A validation loop that breaks instead of returning does not validate all elements.
    bad_break = _run_dewy(
        compiler,
        tmp_path,
        "forall_break_bad",
        """\
bad = (lines:array<string>):>int => {
    cols = if lines.length >? 0 lines[0].length else 0
    loop l in lines if l.length not=? cols break
    let total = 0
    loop r in [0..lines.length) {
        cs = lines[r].chars
        loop c in [0..cols) total += cs[c].length
    }
    total
}
main = () => printl(bad(['ab' 'c']))
""",
        check_only=True,
    )
    assert bad_break.returncode != 0
    assert "cannot prove index is in bounds" in bad_break.stderr, bad_break.stderr

    # A continue bypassing the length check must not establish uniform lengths.
    bad_continue = _run_dewy(
        compiler,
        tmp_path,
        "forall_continue_bad",
        """\
bad = (lines:array<string>):>int => {
    cols = if lines.length >? 0 lines[0].length else 0
    loop l in lines {
        if l.length =? 0 continue
        if l.length not=? cols return -1
    }
    let total = 0
    loop r in [0..lines.length) {
        cs = lines[r].chars
        loop c in [0..cols) total += cs[c].length
    }
    total
}
main = () => printl(bad(['ab' '']))
""",
        check_only=True,
    )
    assert bad_continue.returncode != 0
    assert "cannot prove index is in bounds" in bad_continue.stderr, bad_continue.stderr


def test_w13_written_element_domain(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "written_domain",
        """\
depth = (n:int64<(>? 0)>):>int => {
    let parent:array<int64> = [loop _ in [0..n) -1]
    loop i in [1..n) parent[i] = i - 1
    let steps = 0
    let node = n - 1
    loop node >=? 0 {
        node = parent[node]
        steps += 1
    }
    steps
}
main = () => printl(depth(5))
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "5"

    # Writing a value that can reach n must NOT prove parent[node] in bounds.
    bad = _run_dewy(
        compiler,
        tmp_path,
        "written_domain_bad",
        """\
bad = (n:int64<(>? 0)>):>int => {
    let parent:array<int64> = [loop _ in [0..n) -1]
    loop i in [1..n) parent[i] = i + 1
    let node = n - 1
    loop node >=? 0 {
        node = parent[node]
    }
    0
}
main = () => printl(bad(5))
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert "cannot prove index is in bounds" in bad.stderr, bad.stderr


def test_w13_lockstep_dict_queue(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "lockstep_dict_queue",
        """\
main = () => {
    let names:array<string> = []
    let ids:dict<string int64> = []
    loop h in ["a" "b" "a" "c"] {
        if h not in? ids {
            ids[h] = names.length
            names.push(h)
        }
    }
    loop n in names { printl("{n} {ids[n]}") }
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines() == ["a 0", "b 1", "c 2"]

    # Pushing without inserting into ids must fail.
    bad_missing = _run_dewy(
        compiler,
        tmp_path,
        "lockstep_dict_missing_bad",
        """\
main = () => {
    let names:array<string> = []
    let ids:dict<string int64> = []
    loop h in ["a" "b"] {
        names.push(h)
    }
    loop n in names { printl("{n} {ids[n]}") }
}
""",
        check_only=True,
    )
    assert bad_missing.returncode != 0
    assert "cannot prove the key is in the dictionary" in bad_missing.stderr, bad_missing.stderr

    # Removing keys from ids inside the loop breaks monotonicity and must fail.
    bad_pop = _run_dewy(
        compiler,
        tmp_path,
        "lockstep_dict_pop_bad",
        """\
main = () => {
    let names:array<string> = []
    let ids:dict<string int64> = []
    loop h in ["a" "b"] {
        if h not in? ids {
            ids[h] = names.length
            names.push(h)
        }
        if "a" in? ids { ids.pop("a"); }
    }
    loop n in names { printl("{n} {ids[n]}") }
}
""",
        check_only=True,
    )
    assert bad_pop.returncode != 0
    assert "cannot prove the key is in the dictionary" in bad_pop.stderr, bad_pop.stderr


def test_w13_worklist_membership(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "worklist_membership",
        """\
main = () => {
    let dist:dict<int64 string> = [0->""]
    let queue:array<int64> = [0]
    loop p in @queue {
        if p <? 5 and (p+1) not in? dist {
            dist[p+1] = "{dist[p]}+"
            queue.push(p+1)
        }
    }
    let total = 0
    loop q in queue total += dist[q].length
    printl("{dist.length} {total}")
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "6 15"

    # Pushing a key not inserted into dist must fail.
    bad_push = _run_dewy(
        compiler,
        tmp_path,
        "worklist_push_bad",
        """\
main = () => {
    let dist:dict<int64 string> = [0->""]
    let queue:array<int64> = [0]
    loop p in @queue {
        if p <? 5 and (p+1) not in? dist {
            dist[p+1] = "{dist[p]}+"
            queue.push(p+2)
        }
    }
    printl(dist.length)
}
""",
        check_only=True,
    )
    assert bad_push.returncode != 0
    assert "cannot prove the key is in the dictionary" in bad_push.stderr, bad_push.stderr

    # Seed element not present in dist must fail.
    bad_seed = _run_dewy(
        compiler,
        tmp_path,
        "worklist_seed_bad",
        """\
main = () => {
    let dist:dict<int64 string> = [0->""]
    let queue:array<int64> = [99]
    loop p in @queue {
        if p <? 5 and (p+1) not in? dist {
            dist[p+1] = "{dist[p]}+"
            queue.push(p+1)
        }
    }
    printl(dist.length)
}
""",
        check_only=True,
    )
    assert bad_seed.returncode != 0
    assert "cannot prove the key is in the dictionary" in bad_seed.stderr, bad_seed.stderr


def test_w13_dict_values_nonempty(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "dict_values_nonempty",
        """\
main = () => {
    let by_len:dict<int64 array<string>> = []
    loop w in ["a" "bb" "cc"] {
        if w.length not in? by_len { by_len[w.length] = [] }
        by_len[w.length].push(w)
    }
    loop [n words] in by_len printl("{n}: {words[0]}")
    if 2 in? by_len printl("direct: {by_len[2][0]}")
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines() == ["1: a", "2: bb", "direct: bb"]

    # Storing an empty array without pushing to that key must fail.
    bad_empty = _run_dewy(
        compiler,
        tmp_path,
        "dict_values_empty_bad",
        """\
main = () => {
    let by_len:dict<int64 array<string>> = []
    loop w in ["a" "bb"] {
        if w.length not in? by_len { by_len[w.length] = [] }
    }
    loop [n words] in by_len printl("{n}: {words[0]}")
}
""",
        check_only=True,
    )
    assert bad_empty.returncode != 0
    assert "cannot prove index is in bounds" in bad_empty.stderr, bad_empty.stderr

    # A break between empty store and push must fail.
    bad_break = _run_dewy(
        compiler,
        tmp_path,
        "dict_values_break_bad",
        """\
main = () => {
    let by_len:dict<int64 array<string>> = []
    loop w in ["a" "bb"] {
        if w.length not in? by_len { by_len[w.length] = [] }
        if w =? "bb" break
        by_len[w.length].push(w)
    }
    loop [n words] in by_len printl("{n}: {words[0]}")
}
""",
        check_only=True,
    )
    assert bad_break.returncode != 0
    assert "cannot prove index is in bounds" in bad_break.stderr, bad_break.stderr

    # Clearing an entry value after the loop invalidates nonemptiness.
    bad_post_clear = _run_dewy(
        compiler,
        tmp_path,
        "dict_values_post_clear_bad",
        """\
main = () => {
    let by_len:dict<int64 array<string>> = []
    loop w in ["a" "bb"] {
        if w.length not in? by_len { by_len[w.length] = [] }
        by_len[w.length].push(w)
    }
    if 1 in? by_len { by_len[1].clear() }
    loop [n words] in by_len printl("{n}: {words[0]}")
}
""",
        check_only=True,
    )
    assert bad_post_clear.returncode != 0
    assert "cannot prove index is in bounds" in bad_post_clear.stderr, bad_post_clear.stderr


def test_w13_lockstep_record(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "lockstep_record",
        """\
Forest:type = [parent:array<int64> size:array<int>]
add_node = (@f:Forest):>int64 => {
    let id = f.parent.length
    f.parent.push(id)
    f.size.push(1)
    id
}
main = () => {
    let f = Forest[[] []]
    let a = add_node(@f)
    let b = add_node(@f)
    let total = f.size[a] + f.size[b]
    loop i in [0..3) {
        let c = add_node(@f)
        total += f.size[c]
    }
    printl(total)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "5"

    # Helper pushing only to parent (not size) must NOT prove f.size[a].
    bad = _run_dewy(
        compiler,
        tmp_path,
        "lockstep_record_bad",
        """\
Forest:type = [parent:array<int64> size:array<int>]
add_parent_only = (@f:Forest):>int64 => {
    let id = f.parent.length
    f.parent.push(id)
    id
}
main = () => {
    let f = Forest[[] []]
    let a = add_parent_only(@f)
    printl(f.size[a])
}
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert "index is not in bounds" in bad.stderr, bad.stderr
