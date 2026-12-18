"""An array of generators can be pushed to and lent element by element (`pull(@gens[1])`):
making it uniquely owned no longer copies its move-only elements (compiler/lower_helpers.dewy).
Such an array is never copied, so a shared one cannot occur."""
import subprocess

from tests.support import compiler

PULL = 'pull = (@g:generator<int>):>int? => {\n    loop x in g { return x }\n    none\n}\n'


def run(compiler, tmp_path, source):
    path = tmp_path / 'g.dewy'
    path.write_text(source)
    return subprocess.run([compiler, 'run', path], capture_output=True, text=True)


def test_lend_an_element_of_a_generator_array(compiler, tmp_path):
    ran = run(compiler, tmp_path, PULL + '''main = ():>void => {
    let gens:array<generator<int>> = [lazy loop i in 0..3 {i}  lazy loop i in 5..7 {i}]
    let c = pull(@gens[1])
    let d = pull(@gens[1])
    let e = pull(@gens[0])
    printl"{c} {d} {e}"
}
''')
    assert ran.returncode == 0 and ran.stdout == '5 6 0\n', ran.stdout + ran.stderr


def test_push_to_a_generator_array(compiler, tmp_path):
    ran = run(compiler, tmp_path, PULL + '''main = ():>void => {
    let gens:array<generator<int>> = []
    gens.push(lazy loop i in 0..3 {i * 10})
    gens.push(lazy loop i in 0..3 {i + 100})
    printl"{gens.length} {pull(@gens[1])} {pull(@gens[0])} {pull(@gens[0])}"
}
''')
    assert ran.returncode == 0 and ran.stdout == '2 100 0 10\n', ran.stdout + ran.stderr
