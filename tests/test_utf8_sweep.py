"""Outside bytes become a string only once checked as UTF-8: a saved value that is not UTF-8 is a
TextError (kept as name.bad, as any value that does not read back), and an invite code whose
fields are not UTF-8 is no code. (lib/std/text.jo load_value, lib/rtc.jo rtc_from_code; the
game's asset files and the WebSocket's text: tests/cases/utf8_sweep, test_websocket_utf8.py)"""
import base64
import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience


def build_run(compiler, tmp_path, name, source, env=None):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    binary = tmp_path / name
    built = subprocess.run([compiler, 'build', path, '-o', binary], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, timeout=patience(20), env=env)
    assert ran.returncode == 0, ran.stdout + ran.stderr
    return ran.stdout.decode()


def test_load_value_not_utf8(compiler, tmp_path):
    kept = tmp_path / 'saves' / 'settings'
    kept.mkdir(parents=True)
    (kept / 'settings').write_bytes(b'Settings(name="\xff")')
    out = build_run(compiler, tmp_path, 'settings', '''Settings:type=[volume:float64=0.5 name:string="x"]
main=()=>{
    let got=load_value("settings" Settings[])
    if got is? TextError printl"error: {got.message}" else printl(got)
}
''', env=dict(os.environ, DEWY_SAVE_DIR=str(tmp_path / 'saves')))
    assert out == "error: what is kept under 'settings' is not UTF-8 text\n"
    assert (kept / 'settings.bad').read_bytes() == b'Settings(name="\xff")'


def code(ufrag, pwd=b'secret', host=b'peer.local'):
    b = bytes([1, 0, len(ufrag)]) + ufrag + bytes([len(pwd)]) + pwd + bytes(32)
    b += bytes([1, 0x80, len(host)]) + host + bytes([0x1f, 0x90])
    return base64.urlsafe_b64encode(b).decode().rstrip('=')


@pytest.mark.parametrize('fields, found', [
    ({'ufrag': b'abcd'}, 'code'),
    ({'ufrag': b'ab\xff'}, 'none'),
    ({'ufrag': b'abcd', 'pwd': b'\xc0\xaf'}, 'none'),
    ({'ufrag': b'abcd', 'host': b'\xed\xa0\x80'}, 'none'),
], ids=['valid', 'ufrag', 'pwd', 'host'])
def test_invite_code_fields_utf8(compiler, tmp_path, fields, found):
    out = build_run(compiler, tmp_path, 'invite', f'''import rtc
main=()=>{{
    let d=rtc.rtc_from_code("{code(**fields)}")
    printl(if d is? none "none" else "code")
}}
''')
    assert out == found + '\n'
