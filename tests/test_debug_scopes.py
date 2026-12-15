"""What a debugger lists in a program built with `-g` (compiler/debug_scopes.dewy, native_debug.dewy
and dwarf_format.dewy): a variable from its declaration to the end of its block, with its value;
a loop's counter at each step; a closure's captures; a method's fields; and lines that stop
where they read. gdb reads the program's DWARF."""
import platform
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

SOURCE = '''Counter:type = [
    count:int
    name:string
    bump = (by:int):>int => {
        count += by
        count
    }
]
twice = (n:int):>int => n * 2
show = (n:int) => {
    if n >? 2 {
        let big = n * 10
        printl"{big}"
    }
    let after = n + 1
    printl"{after}"
}
wide = (a:int64 b:int64) => {
    let total = a + b
    let base = 10
    printl"{total} {base}"
}
cells = () => {
    let n = 0
    let more = ($capture @n) => {
        n += 1
    }
    more()
    printl"{n}"
}
main = () => {
    let xs = [5 6]
    loop i in 0..xs.length-1 {
        printl"{i}"
    }
    loop x in xs {
        printl"{x}"
    }
    let offset = 100
    let add = (k:int):>int => {
        let sum = k + offset
        sum
    }
    let c = Counter(count=1 name="c")
    printl"{add(1)} {c.bump(2)} {twice(4)}"
    show(3)
    show(1)
    wide(1 2)
    cells()
}
'''
LINES = SOURCE.splitlines()


def at(text, skip=0):
    """the line holding text"""
    return [i + 1 for i, line in enumerate(LINES) if text in line][skip]


@pytest.fixture(scope='module')
def program(compiler, tmp_path_factory):  # noqa: F811
    if platform.system() != 'Linux' or platform.machine() != 'x86_64' or not shutil.which('gdb'):
        pytest.skip('native Linux x86-64 with gdb required')
    directory = tmp_path_factory.mktemp('scopes')
    source = directory / 'program.dewy'
    source.write_text(SOURCE)
    built = subprocess.run([compiler, 'build', source, '-g', '-o', directory / 'program'],
                           capture_output=True, text=True, timeout=patience(120), check=False)
    assert built.returncode == 0, built.stdout + built.stderr
    printers = compiler.parent.parent / 'lib/debug/dewy_gdb.py'

    def stops(*lines):
        """each stop at the lines' breakpoints: (line, function, its arguments and locals)"""
        commands = ['set pagination off', f'source {printers}', *(f'break {source}:{n}' for n in lines)]
        script = '\n'.join([*commands, 'python', 'import gdb', 'def go():',
                            '    gdb.execute("run > /dev/null")',
                            '    while gdb.selected_inferior().pid:',
                            '        f = gdb.selected_frame()',
                            '        print("@", f.find_sal().line, f.name())',
                            '        for what in ("args", "locals"): print(gdb.execute("info " + what, to_string=True))',
                            '        gdb.execute("continue", to_string=True)',
                            'go()', 'end'])
        (directory / 'script').write_text(script)
        run = subprocess.run(['gdb', '-batch', '-nx', '-x', directory / 'script', directory / 'program'],
                             capture_output=True, text=True, timeout=patience(60), check=False)
        found = []
        for part in run.stdout.split('\n@ ')[1:]:
            head, _, rest = part.partition('\n')
            line, name = head.split(' ', 1)
            found.append((int(line), name, dict(re.findall(r'^(\w+) = (.*)$', rest, re.M))))
        assert found, run.stdout + run.stderr
        return found
    return stops


def test_a_variable_shows_from_its_declaration_to_the_end_of_its_block(program):
    first, branch, after, end = at('if n >? 2'), at('printl"{big}"'), at('printl"{after}"'), at('let after')
    stops = program(first, branch, end, after)
    assert stops == [
        (first, 'show', {'n': '3'}), (branch, 'show', {'n': '3', 'big': '30'}),
        (end, 'show', {'n': '3'}), (after, 'show', {'n': '3', 'after': '4'}),
        (first, 'show', {'n': '1'}), (end, 'show', {'n': '1'}), (after, 'show', {'n': '1', 'after': '2'}),
    ]


def test_a_loop_shows_its_counter_and_element_at_each_step(program):
    stops = program(at('printl"{i}"'), at('printl"{x}"'))
    assert [values for _, _, values in stops] == [
        {'xs': '[5 6]', 'i': '0'}, {'xs': '[5 6]', 'i': '1'}, {'xs': '[5 6]', 'x': '5'}, {'xs': '[5 6]', 'x': '6'}]


def test_a_closure_shows_what_it_captured(program):
    (line, name, values), = program(at('        sum'))
    assert name == 'add' and values == {'k': '1', 'sum': '101', 'offset': '100'}


def test_the_line_a_closure_is_made_on_stops_once_there(program):
    (line, name, values), = program(at('let add'))
    assert (line, name) == (at('let add'), 'main') and 'offset' in values and 'add' not in values


def test_a_method_shows_its_receivers_fields(program):
    (line, name, values), = program(at('        count', 1))
    assert name == 'bump' and values == {'count': '3', 'name': '"c"', 'by': '2'}


def test_a_shared_variable_shows_its_value(program):
    stops = program(at('n += 1'), at('printl"{n}"'))
    assert [values.get('n') for _, _, values in stops] == ['0', '1']


def test_a_function_on_one_line_shows_its_parameters(program):
    (line, name, values), = program(at('twice ='))
    assert name == 'twice' and values == {'n': '4'}


def test_integers_kept_in_words_show_their_value(program):
    (_, _, values), = program(at('{total} {base}'))
    assert values['total'] == '3' and values['base'] == '10'


def test_a_function_that_gives_nothing_stops_at_its_closing_brace(program):
    brace = at('printl"{after}"') + 1
    assert [(line, values['after']) for line, _, values in program(brace)] == [(brace, '4'), (brace, '2')]
