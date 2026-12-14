"""`$breakpoint`'s prompt wherever a program reaches one: in an imported file, a method, a closure,
a generic function, a task, a `parallel` body, and in `main` while tasks run. The program's other
threads wait while it is open, and an input that fails leaves the program as it was."""
import os
import platform
import select
import signal
import time

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_breakpoint_prompt import run
from tests.waiting import patience

pytestmark = pytest.mark.skipif(platform.system() != 'Linux', reason='the prompt hosts programs on Linux')

HELPER = '''factor = 3
let calls = 0
inner = (v:int):>int => v * factor
f = (x:int):>int => {
    let y = inner(x)
    calls += 1
    $breakpoint
    y
}
g = (z:int):>int => {
    let calls = "mine"
    $breakpoint
    z + calls.length
}
'''

# (`wait_a_bit` ends only once a `work` is past its breakpoint, so it is still waiting while the
# prompt is open, however long the program takes to get there)
TASKS = '''let past = channel<int>(4)
work = (n:int):>int => {
    let xs = [1 2 3]
    let k = n * 2
    $breakpoint
    past.send(n);
    k + xs.length
}
wait_a_bit = () => {
    past.receive or_throw;
    printl"waited"
}
dive = (n:int):>int => 1 + dive(n + 1)
main = () => {
    concurrent {
        spawn wait_a_bit()
        let a = spawn work(21)
    }
    printl"got {a}"
}
'''


def imported(tmp_path, main, helper=HELPER):
    (tmp_path / 'lib').mkdir(exist_ok=True)
    (tmp_path / 'lib' / 'helper.dewy').write_text(helper)
    (tmp_path / 'middle.dewy').write_text('from p"lib/helper.dewy" import f, g\nhalf = (x:int):>int => f(x) + g(1)\n')
    return 'from p"middle.dewy" import half\n' + main


def test_an_imported_file_has_its_own_names(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'y\nfactor\ninner(7)\ncalls\ncalls = 50\ny = 100\n\\c\nz\ncalls\n\\c\n',
              imported(tmp_path, 'main = () => printl(half(3))\n'))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['9', '3', '21', '1', '1', '"mine"', '105'], ran.stdout + ran.stderr
    assert '── breakpoint at helper.dewy:7 ──' in ran.stderr


def test_a_name_means_what_it_did_after_a_breakpoint_with_its_own(compiler, tmp_path):  # noqa: F811
    # (`calls` is a local at the first breakpoint, and the file's own at the second)
    ran = run(compiler, tmp_path, 'calls\n\\c\ncalls\nx\n\\c\n',
              imported(tmp_path, 'main = () => printl(half(3))\n', HELPER).replace('half', 'both'),)
    assert 'both' in ran.stderr  # (no such name: the file that has it is read as it is)
    (tmp_path / 'middle.dewy').write_text('from p"lib/helper.dewy" import f, g\nboth = (x:int):>int => g(x) + f(1)\n')
    ran = run(compiler, tmp_path, 'calls\n\\c\ncalls\nx\nz\n\\c\n', 'from p"middle.dewy" import both\nmain = () => printl(both(3))\n')
    assert ran.stdout.splitlines() == ['"mine"', '1', '1', '10'], ran.stdout + ran.stderr
    assert "unknown name 'z'" in ran.stderr


def test_a_method_has_its_receivers_fields(compiler, tmp_path):  # noqa: F811
    source = '''Counter:type = [
    count:int
    name:string
    bump = (by:int):>int => {
        count += by
        $breakpoint
        count
    }
]
main = () => {
    let c = Counter(count=10 name="c")
    printl"{c.bump(3)} {c}"
}
'''
    ran = run(compiler, tmp_path, 'count\nby\nname\ncount = count * 2\nname = "d"\n\\c\n', source)
    assert ran.stdout.splitlines() == ['13', '3', '"c"', '26 [count=26 name="d"]'], ran.stdout + ran.stderr
    assert '  count = 13\n' in ran.stderr and '  name = "c"\n' in ran.stderr and '  by = 3\n' in ran.stderr


def test_a_closure_has_what_it_captures(compiler, tmp_path):  # noqa: F811
    source = '''main = () => {
    let offset = 100
    let unused = [1 2]
    let label = "sum"
    let add = (n:int):>int => {
        $breakpoint
        let t = n + offset
        printl"{label} {t}"
        t
    }
    printl"{add(1)} {unused}"
    let each = (n:int):>int => { $breakpoint; n }
    printl([7 8].map(@each))
}
'''
    ran = run(compiler, tmp_path, 'offset + n\nlabel\nunused\nn = 5\n\\c\nn\n\\c\nn\n\\c\n', source)
    assert ran.stdout.splitlines() == ['101', '"sum"', 'sum 105', '105 [1 2]', '7', '8', '[7 8]'], ran.stdout + ran.stderr
    assert "unknown name 'unused'" in ran.stderr
    assert '  offset = 100\n' in ran.stderr and '  unused =' not in ran.stderr


def test_a_generic_function_has_each_types_own(compiler, tmp_path):  # noqa: F811
    source = '''biggest = <T>(a:T b:T):>T => {
    let top = if a >? b {a} else {b}
    $breakpoint
    top
}
main = () => {
    printl(biggest(3 9))
    printl(biggest("a" "b"))
}
'''
    ran = run(compiler, tmp_path, 'top + 1\ntop = 4\n\\c\ntop.length\na = "z"\n\\c\n', source)
    assert ran.stdout.splitlines() == ['10', '4', '1', 'b'], ran.stdout + ran.stderr


def test_a_task_stops_with_the_others_waiting(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'k\nxs.push(4)\nxs\nk = 1000\n\\c\n', TASKS)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['42', '[1 2 3 4]', 'waited', 'got 1004'], ran.stdout + ran.stderr
    assert "(the program's 2 other threads wait until this one continues)" in ran.stderr


def test_a_failing_input_in_a_task_leaves_the_program_as_it_was(compiler, tmp_path):  # noqa: F811
    ran = run(compiler, tmp_path, 'xs.push(4); panic("boom")\nxs\nxs[99]\ndive(1)\nnope\nk\n\\c\n', TASKS)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['[1 2 3]', '42', 'waited', 'got 45'], ran.stdout + ran.stderr
    assert 'boom' in ran.stderr and 'out of bounds' in ran.stderr and 'stack overflow' in ran.stderr


def test_an_input_in_a_task_may_run_tasks_of_its_own(compiler, tmp_path):  # noqa: F811
    # (the breakpoint its own task reaches does not stop)
    ran = run(compiler, tmp_path, 'one = () => {\n  concurrent {\n    let q = spawn work(1)\n  }\n  printl"one {q}"\n}\none()\n\\c\n', TASKS)
    assert ran.stdout.splitlines()[0] == 'one 5' and 'got 45' in ran.stdout, ran.stdout + ran.stderr


@pytest.mark.parametrize('text, status', [('k\n\\q\n', 130), ('exit(9)\n', 9), ('', 0)])
def test_a_breakpoint_in_a_task_ends_the_program_or_goes_on(compiler, tmp_path, text, status):  # noqa: F811
    ran = run(compiler, tmp_path, text, TASKS)
    assert ran.returncode == status, ran.stdout + ran.stderr
    assert ('got 45' in ran.stdout) == (status == 0)


def test_every_task_that_stops_has_its_turn(compiler, tmp_path):  # noqa: F811
    source = '''work = (n:int):>int => {
    $breakpoint
    n
}
main = () => {
    concurrent {
        let a = spawn work(1)
        let b = spawn work(2)
        let c = spawn work(3)
    }
    printl"{a + b + c}"
}
'''
    source = source.replace('{a + b + c}', '{[a b c]}')
    ran = run(compiler, tmp_path, 'n = n * 10\n\\c\n' * 3, source)
    assert ran.returncode == 0 and ran.stdout == '[10 20 30]\n', ran.stdout + ran.stderr


def test_main_stops_while_its_tasks_run(compiler, tmp_path):  # noqa: F811
    source = '''tick = () => {
    loop i in 0..3 { sleep(5ms) or_throw }
    printl"ticked"
}
main = () => {
    concurrent {
        spawn tick()
        let xs = [1 2 3]
        $breakpoint
        printl"main {xs}"
    }
}
'''
    ran = run(compiler, tmp_path, 'xs.push(4)\nxs\n\\c\n', source)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert sorted(ran.stdout.splitlines()) == ['[1 2 3 4]', 'main [1 2 3 4]', 'ticked'], ran.stdout + ran.stderr


def test_a_parallel_body_stops(compiler, tmp_path):  # noqa: F811
    source = '''main = () => {
    let ys = [1 2 3 4]
    let by = 2
    parallel @y in ys {
        y *= by
        if y =? 6 { $breakpoint }
    }
    printl"{ys}"
}
'''
    ran = run(compiler, tmp_path, 'y\nby\ny = 100\n\\c\n', source)
    assert ran.returncode == 0 and ran.stdout.splitlines() == ['6', '2', '[2 4 100 8]'], ran.stdout + ran.stderr


def test_ctrl_c_stops_an_input_and_then_the_program(compiler, tmp_path):  # noqa: F811
    import pty
    # (a task that far outlasts the test, so only ctrl-c ends the program; and a line the program
    # prints once it runs again after the prompt, when a ctrl-c is its own)
    source = TASKS.replace('    printl"waited"\n', '    loop true { sleep(5ms) or_throw }\n')
    (tmp_path / 'program.dewy').write_text(source.replace('    $breakpoint\n', '    $breakpoint\n    printl"resumed"\n'))
    pid, fd = pty.fork()
    if pid == 0:
        signal.signal(signal.SIGINT, signal.SIG_DFL)  # (as a shell starts it, whatever runs the tests)
        os.chdir(tmp_path)
        os.environ.update(TMPDIR=str(tmp_path), DEWY_REPL_HISTORY='')
        os.execv(compiler, [str(compiler), 'program.dewy'])
    seen = b''

    def until(what):
        nonlocal seen
        end = time.monotonic() + patience(60)
        while what not in seen:
            assert time.monotonic() < end, seen
            if select.select([fd], [], [], 0.1)[0]:
                seen += os.read(fd, 4096)
        seen = seen[seen.index(what) + len(what):]
    try:
        until(b'>>> ')
        os.write(fd, b'printl"spin{1+1}"; loop true {}\r')
        until(b'spin2')  # (the input is running: a ctrl-c now stops it)
        os.write(fd, b'\x03')
        until(b'interrupted; the program is as it was')
        until(b'>>> ')
        os.write(fd, b'k + 1\r')
        until(b'43')
        until(b'>>> ')
        os.write(fd, b'\\c\r')
        until(b'resumed')  # (before this the terminal may still be the prompt's, which reads ctrl-c as a key)
        os.write(fd, b'\x03')
        end = time.monotonic() + patience(60)
        ended = 0
        while not ended and time.monotonic() < end:
            if select.select([fd], [], [], 0.1)[0]:
                try:
                    os.read(fd, 4096)
                except OSError:
                    pass
            ended, status = os.waitpid(pid, os.WNOHANG)
        assert ended, 'ctrl-c did not end the program after the prompt'
        assert os.waitstatus_to_exitcode(status) == 128 + signal.SIGINT, status
    finally:
        try:
            os.killpg(pid, signal.SIGKILL)  # (the compiler and the program it hosts)
        except ProcessLookupError:
            pass
        os.close(fd)
