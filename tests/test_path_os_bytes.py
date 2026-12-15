"""A Path holds the system's bytes for a name, UTF-8 or not: walk, glob and cwd give paths that
open, rename and delete the files they name; `path as string | InvalidUtf8` is checked, "{path}"
shows \\xFF, and `p"{dir}/x"` joins the path's bytes. (lib/std/files.jo __path_from_os,
lib/core/os.jo __zstr, compiler/file_relative_paths.dewy path_pieces_raw)"""
import os
import subprocess
import sys

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience

pytestmark = pytest.mark.skipif(sys.platform != 'linux', reason='byte names on a Linux file system')

PROGRAM = r'''main = (argv:array<string>) => {
    let dir = p"{cwd}/{argv.get(1) ?? "."}"
    let found = dir.walk or_throw
    loop e in found {
        printl("walk {e}")
        let text = e as string | InvalidUtf8
        printl("text {if text is? InvalidUtf8 "InvalidUtf8" else text}")
        let data = e.read_bytes or_throw
        printl("read {data.length}")
        let moved = p"{e}.moved"
        e.rename(moved) or_throw;
        printl("renamed {moved.exists} {not e.exists}")
    }
    loop g in dir.glob"**/*.moved" {
        printl("glob {g}")
        g.unlink or_throw;
        printl("deleted {not g.exists}")
    }
    let here = cwd
    printl("cwd {here.name} {(here as string | InvalidUtf8) is? InvalidUtf8}")
    let plain = p"/tmp/plain.txt" as string | InvalidUtf8
    printl("plain {plain ?? "?"} {p"/tmp/plain.txt" as string}")
}
'''


def test_path_os_bytes_round_trip(compiler, tmp_path):
    source = tmp_path / 'paths.dewy'
    source.write_text(PROGRAM)
    binary = tmp_path / 'paths'
    built = subprocess.run([compiler, 'build', source, '-o', binary], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    root = os.fsencode(tmp_path / 'files')
    os.makedirs(root)
    with open(root + b'/bad\xff\xfename.txt', 'wb') as f:
        f.write(b'hello')
    os.makedirs(root + b'/dir\xc0')
    with open(root + b'/dir\xc0/ok.txt', 'wb') as f:
        f.write(b'abc')
    odd = root + b'/cwd\xfe'
    os.makedirs(odd)
    ran = subprocess.run([binary, root], capture_output=True, timeout=patience(20), cwd=odd)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    lines = ran.stdout.decode().splitlines()
    base = (tmp_path / 'files').as_posix()
    assert lines == [
        f'walk {base}/bad\\xFF\\xFEname.txt', 'text InvalidUtf8', 'read 5', 'renamed true true',
        f'walk {base}/dir\\xC0/ok.txt', 'text InvalidUtf8', 'read 3', 'renamed true true',
        f'glob {base}/bad\\xFF\\xFEname.txt.moved', 'deleted true',
        f'glob {base}/dir\\xC0/ok.txt.moved', 'deleted true',
        'cwd cwd\U0010FFFE true',
        'plain /tmp/plain.txt /tmp/plain.txt',
    ], lines
    assert sorted(os.listdir(root)) == sorted([b'cwd\xfe', b'dir\xc0'])
    assert os.listdir(root + b'/dir\xc0') == []


def build(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    binary = tmp_path / name
    built = subprocess.run([compiler, 'build', path, '-o', binary], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    return binary


# A name that holds one of U+10FF80..U+10FFFF itself: its bytes are escaped too, so they come
# back exactly; it is UTF-8, so `as string` gives the name's own text.
REAL = r'''main = (argv:array<string>) => {
    let dir = p"{cwd}/{argv.get(1) ?? "."}"
    loop e in dir.walk or_throw {
        let text = e as string | InvalidUtf8
        let shown = if text is? InvalidUtf8 "InvalidUtf8" else "{text.endswith("/real\u{10FF80}\u{10FFFF}.txt")}"
        printl("text {shown}")
        printl("read {(e.read_bytes or_throw).length}")
        let moved = p"{e}.moved"
        e.rename(moved) or_throw;
        printl("renamed {moved.exists} {not e.exists}")
    }
}
'''


def test_path_os_bytes_real_escape_characters(compiler, tmp_path):
    binary = build(compiler, tmp_path, 'real', REAL)
    root = os.fsencode(tmp_path / 'files')
    os.makedirs(root)
    name = 'real\U0010FF80\U0010FFFF.txt'.encode()
    with open(root + b'/' + name, 'wb') as f:
        f.write(b'1234')
    ran = subprocess.run([binary, root], capture_output=True, timeout=patience(20))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.decode().splitlines() == ['text true', 'read 4', 'renamed true true']
    assert os.listdir(root) == [name + b'.moved']


# Text from outside a path (here typed in) holding one of U+10FF80..U+10FFFF names the byte it
# stands for, once it is in a path.
TYPED = r'''main = (argv:array<string>) => {
    let typed = readl or_throw
    let file = p"{cwd}/{argv.get(1) ?? "."}/{typed}"
    file.write_text("x") or_throw;
    printl(file)
}
'''


def test_path_os_bytes_typed_text(compiler, tmp_path):
    binary = build(compiler, tmp_path, 'typed', TYPED)
    root = os.fsencode(tmp_path / 'files')
    os.makedirs(root)
    ran = subprocess.run([binary, root], input='name\U0010FF80\U0010FFFF\n'.encode(), capture_output=True, timeout=patience(20))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert os.listdir(root) == [b'name\x80\xff']
    assert ran.stdout.decode().endswith('/name\\x80\\xFF\n'), ran.stdout


# walk and glob give the order of the system's bytes (as `ls` sorts them), not of the escaped text
ORDER = r'''main = (argv:array<string>) => {
    let dir = p"{cwd}/{argv.get(1) ?? "."}"
    loop e in dir.walk or_throw printl("walk {e.name.length} {e}")
    loop e in dir.glob"*" printl("glob {e}")
}
'''


def test_path_os_bytes_order(compiler, tmp_path):
    binary = build(compiler, tmp_path, 'order', ORDER)
    root = os.fsencode(tmp_path / 'files')
    os.makedirs(root)
    names = [b'a\x80', 'aé'.encode(), b'a\xff', b'b', 'a\U0010FF80'.encode(), b'a\xc3']
    for name in names:
        open(root + b'/' + name, 'wb').close()
    ran = subprocess.run([binary, root], capture_output=True, timeout=patience(20))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    lines = ran.stdout.decode().splitlines()
    base = (tmp_path / 'files').as_posix()

    def shown(name):
        return name.decode() if _utf8(name) else ''.join(chr(b) if b < 0x80 else f'\\x{b:02X}' for b in name)

    order = sorted(names)
    walked = [line.split(' ', 2)[2] for line in lines if line.startswith('walk ')]
    globbed = [line[5:] for line in lines if line.startswith('glob ')]
    assert walked == [f'{base}/{shown(n)}' for n in order], walked
    assert globbed == walked


def _utf8(b):
    try:
        b.decode()
        return True
    except UnicodeDecodeError:
        return False
