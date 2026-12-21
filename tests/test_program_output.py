"""Replacing a native executable commits only the requested directory entry."""
import os
import stat
import subprocess
import sys

import pytest

from tests.support import compiler
from tests.waiting import patience


pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='POSIX executable publication')


def build(compiler, out, *flags, limited=False):
    source = out.parent / 'main.jo'
    source.write_text('main = () -> int: 37\n')
    command = [str(compiler), 'build', source, *flags, '-o', out]
    if limited:
        # Have the kernel return EFBIG after a short write instead of killing
        # the compiler. Only this child inherits the limit.
        command = [sys.executable, '-c', '''
import os, resource, signal, sys
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024))
os.execv(sys.argv[1], sys.argv[1:])
''', *command]
    return subprocess.run(command, capture_output=True, text=True, timeout=patience(60),
                          env=dict(os.environ, DEWY_NO_CACHE='1'))


def test_hard_links_and_open_readers_keep_old_inode(compiler, tmp_path):
    out = tmp_path / 'app'
    other = tmp_path / 'other'
    out.write_bytes(b'old')
    os.link(out, other)
    with out.open('rb') as reader:
        result = build(compiler, out)
        assert result.returncode == 0, result.stderr
        assert reader.read() == b'old'
    assert not os.path.samefile(out, other)
    assert other.read_bytes() == b'old'
    assert stat.S_IMODE(out.stat().st_mode) == 0o755
    assert subprocess.run([out], timeout=patience(10)).returncode == 37
    assert set(tmp_path.iterdir()) == {out, other, tmp_path / 'main.jo'}


@pytest.mark.parametrize('target', ['x86_64-linux', 'x86_64-windows', 'aarch64-mac'])
def test_short_write_preserves_output_and_removes_sibling(compiler, tmp_path, target):
    out = tmp_path / 'program'
    out.write_bytes(b'previous')
    out.chmod(0o750)
    old = out.stat()
    result = build(compiler, out, '--target', target, limited=True)
    assert result.returncode != 0 and 'cannot write' in result.stderr, result.stderr
    assert out.read_bytes() == b'previous' and out.stat().st_ino == old.st_ino
    assert out.stat().st_mode == old.st_mode
    assert set(tmp_path.iterdir()) == {out, tmp_path / 'main.jo'}


def test_replacing_dangling_link_never_creates_its_target(compiler, tmp_path):
    target = tmp_path / 'missing'
    out = tmp_path / 'linked'
    out.symlink_to(target.name)
    result = build(compiler, out)
    assert result.returncode == 0, result.stderr
    assert not out.is_symlink() and os.access(out, os.X_OK)
    assert not target.exists()


@pytest.mark.skipif(sys.platform != 'linux' or os.uname().machine != 'x86_64',
                    reason='Linux x86-64 file metadata')
def test_replace_keeps_permission_bits_and_owner(compiler, tmp_path):
    out = tmp_path / ('x' * 255)
    out.write_bytes(b'old')
    out.chmod(0o750)
    old = out.stat()
    result = build(compiler, out)
    assert result.returncode == 0, result.stderr
    new = out.stat()
    assert (new.st_uid, new.st_gid, stat.S_IMODE(new.st_mode)) == (old.st_uid, old.st_gid, 0o750)
    assert new.st_ino != old.st_ino


def test_unpublishable_destination_leaves_no_sibling(compiler, tmp_path):
    directory = tmp_path / 'taken'
    directory.mkdir()
    result = build(compiler, directory)
    assert result.returncode != 0 and 'cannot write' in result.stderr, result.stderr
    assert directory.is_dir() and not list(directory.iterdir())
    assert set(tmp_path.iterdir()) == {directory, tmp_path / 'main.jo'}
