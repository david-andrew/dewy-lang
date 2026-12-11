"""The proof mutation tester (tools/compiler/proof_mutants.py): its mutations and its oracle."""
import random
import subprocess

from tests.support import compiler  # noqa: F401
from tools.compiler import proof_mutants as pm

PROGRAM = '''Counts:type = [hits:int64]
bump = (@n:int64 v:int64):>void => { n = v }
best = (x:array<int64> far:int64):>int64 => {
    let k:int64 = 0
    let j:int64 = 1
    if x.length =? 0 return 0
    loop i in [0..x.length) {
        if x[i] >? 1 { k = i }
        k = k + 0
        j += 1
    }
    loop @e in x { e = e + 1 }
    x[k]
}
main = () => printl(best([1 2 3] 77))
'''


def test_insertion_points_stay_inside_blocks():
    defs = pm.definitions(PROGRAM)
    assert [(d.start, d.end) for d in defs] == [(1, 1), (2, 13)]
    body = defs[1]
    text_points = {PROGRAM[p.offset:].split('\n')[0].strip() for p in body.points if not p.inline}
    assert 'let k:int64 = 0' in text_points and 'x[k]' in text_points
    # never inside a parenthesized list, a string, or before an else
    assert not any(t.startswith(('else', '}', ')')) for t in text_points)
    assert any(p.inline for p in body.points)


def test_every_style_mutates_a_reachable_program():
    sites = [i for i, line in enumerate(PROGRAM.split('\n')) if 'x[k]' in line or 'x[i]' in line]
    made = {}
    for seed in range(40):
        mutator = pm.Mutator(PROGRAM, sites, random.Random(seed))
        for style in pm.STYLES:
            mutant = mutator.mutate(style)
            if mutant is not None:
                assert mutant.source != PROGRAM and mutant.style == style
                made.setdefault(style, mutant)
    assert set(pm.STYLES) - set(made) <= {'global', 'result'}
    assert 'x.extend(x)' in made['extend self'].source
    assert '[0..x.length]' in made['inclusive range'].source
    assert '__pm_set = <T>(@n:T v:T)' in made['helper'].source or '__pm_clear' in made['helper'].source


def test_collections_and_types_are_told_apart():
    assert pm.collection('let xs:array<int64> = []\n', 'xs')
    assert not pm.collection('s = xs[k]\n', 's')
    assert pm.type_of('let k:int64<(>=? 0)> = 0', 'k') == 'int64<(>=? 0)>'
    assert pm.type_of('let a = 0', 'a') == 'int'


def test_a_failed_check_is_found_and_shrunk(compiler, tmp_path):  # noqa: F811
    # A deliberately wrong premise at an FFI boundary stands in for a wrong fact rule.
    program = pm.Program('external', "$extern(name='abs')\ntest_negative=(x:int32):>int32<(<? 0)>\n"
                         'accept=(n:int32<(<=? 0)>):>void=>printl(n)\n'
                         'unused=():>int64=>{\n    7\n}\n'
                         'main=():>void=>$unsafe {accept(test_negative(-17))}\n', None, 'external.dewy')
    runner = pm.Runner(compiler, tmp_path)
    status, detail = runner.check(program, program.text)
    assert (status, detail) == ('violated', 'refinement at line 7')
    shrunk = pm.shrink(runner, program, program.text, 'refinement', 60)
    assert 'unused' not in shrunk and runner.check(program, shrunk)[0] == 'violated'
    assert runner.check(program, 'main=()=>printl(1)\n')[0] == 'ok'
    assert runner.check(program, 'main=()=>printl(nope)\n')[0] == 'rejected'


def test_runaway_mutants_are_inconclusive(compiler, tmp_path, monkeypatch):  # noqa: F811
    # Self-extension in a loop doubles an array without bound; a mutant may also never stop.
    monkeypatch.setattr(pm, 'RUN_SECONDS', 3)
    program = pm.Program('runaway', '', None, 'runaway.dewy')
    runner = pm.Runner(compiler, tmp_path)
    grows = 'main = () => {\n    let xs = [1 2 3]\n    loop _ in [0..80) { xs.extend(xs) }\n    printl(xs.length)\n}\n'
    spins = 'main = () => {\n    let n:int64 = 0\n    loop true { n = (n + 1) % 7 }\n    printl(n)\n}\n'
    for text in (grows, spins):
        status, _ = runner.check(program, text)
        assert status in ('inconclusive', 'rejected')
    assert runner.check(program, grows)[0] == 'inconclusive'


def test_result_style_changes_what_a_function_returns():
    text = ('half = (n:int64):>int64 => n // 2\n'
            'last = (xs:array<int64>):>int64 => {\n    if xs.length =? 0 { return 0 }\n    return xs.length - 1\n}\n'
            'main = () => printl(half(4))\n')
    seen = set()
    for seed in range(30):
        mutant = pm.Mutator(text, [4], random.Random(seed)).mutate('result')
        seen.add(mutant.note.split('returns ')[1])
    assert '`(n // 2)+1`' in seen or '`(n // 2)-1`' in seen or '`-(n // 2)`' in seen
    assert any('xs.length - 1' in note for note in seen)


def test_a_compile_time_runaway_is_inconclusive(compiler, tmp_path):  # noqa: F811
    # `primes.extend(primes)` in a loop a `const` table runs at compile time grows until the
    # compiler's memory runs out: inconclusive, never a compiler crash.
    ladder = pm.ROOT / 'tests/ladder/63_compiletime_tables/design.dewy'
    lines = ladder.read_text().split('\n')
    lines.insert(24, '                primes.extend(primes)')  # (where the nightly's mutant put it)
    text = '\n'.join(lines)
    runner = pm.Runner(compiler, tmp_path)
    status, detail = runner.check(pm.Program('tables', text, None, 'tables.dewy'), text)
    assert status in ('inconclusive', 'rejected'), detail


def test_the_corpus_keeps_programs_without_indexing():
    # A push/pop stack proves lengths with no `x[i]`: it is mutated too.
    labels = {program.label for program in pm.corpus()}
    assert 'tests/cases/lent_stack/array.dewy' in labels


def test_added_programs_lists_a_branchs_new_programs():
    assert pm.added_programs('HEAD') == []
    # (CI checks out only the latest commit)
    if subprocess.run(['git', 'rev-parse', '-q', '--verify', 'HEAD~3'], capture_output=True, cwd=pm.ROOT).returncode:
        return
    added = pm.added_programs('HEAD~3')
    assert all(name.endswith('.dewy') for name in added)


def test_the_corpus_takes_programs_that_exit_panic_or_read_input():
    by_label = {program.label: program for program in pm.corpus()}
    # a program that exits or panics on purpose, with the code its own run gives
    assert by_label['tests/cases/coverffi_exit/on_exit_code.dewy'].exit == 7
    assert any(program.exit == 101 for program in by_label.values())
    # a case's arguments and standard input, and a ladder program's (`{dir}` its directory)
    assert any(program.args for program in by_label.values() if program.label.startswith('tests/cases/'))
    assert any(program.stdin for program in by_label.values() if program.label.startswith('tests/ladder/'))
    tally = by_label['tests/ladder/140_word_tally/design.dewy']
    assert tally.args and '{dir}' not in ' '.join(tally.args)
    # nothing the compiler must reject, and nothing that runs only on the web
    assert 'tests/ladder/66_reject_implicit_copy/design.dewy' in by_label  # (a ladder reject is found rejected)
    assert not any(label.endswith('.err') for label in by_label)


def test_a_program_keeps_its_relative_imports(tmp_path):
    # `p"../../fixtures/x.dewy"` and the siblings beside the program resolve in the copy
    home = pm.mirror(pm.ROOT / 'tests/cases/modules', 'import_lists.dewy', tmp_path)
    assert home == tmp_path / 'tests/cases/modules'
    assert (home / 'splat.dewy').is_symlink() and not (home / 'import_lists.dewy').exists()
    assert (home / '../../fixtures/import_lists/lib.dewy').resolve().is_file()


def test_programs_with_a_failing_exit_are_run_to_that_exit(compiler, tmp_path):  # noqa: F811
    runner = pm.Runner(compiler, tmp_path)
    text = 'main = () => {\n    printl("done")\n    exit(7)\n}\n'
    quits = pm.Program('quits', text, None, 'quits.dewy', exit=7)
    assert runner.check(quits, text) == ('ok', '')
    assert runner.check(pm.Program('quits', text, None, 'quits.dewy'), text) == ('failed', 'exit 7')
    echo = 'main = () => printl(console.read_line)\n'
    assert runner.check(pm.Program('echo', echo, None, 'echo.dewy', stdin=b'hi\n'), echo) == ('ok', '')


def test_the_corpus_runner_passes_its_reference_compiler_to_the_mutation_suite(monkeypatch, tmp_path):
    import sys
    from tools.compiler import proof_corpus, proof_matrix
    seen = {}
    monkeypatch.setattr(proof_matrix, 'run', lambda compiler, **kw: seen.setdefault('matrix', kw) and 0)
    monkeypatch.setattr(pm, 'run', lambda compiler, **kw: seen.setdefault('mutants', kw) and 0)
    monkeypatch.setattr(proof_corpus.proof_mutants, 'run', pm.run)
    monkeypatch.setattr(sys, 'argv', ['proof_corpus', '--compiler', sys.executable, '--suite', 'mutants',
                                      '--reference', sys.executable, '--minutes', '1'])
    proof_corpus.main()
    assert seen['matrix']['reference'] == seen['mutants']['reference_compiler'] == proof_corpus.Path(sys.executable).resolve()
