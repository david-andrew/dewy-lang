"""`zoned(text pattern)` warns of no zone only when the pattern does not read one (`VV`)."""
import subprocess

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience

SOURCE = """const P = "yyyy-MM-dd HH:mm VV"
main = () => {
    let s = "2026-11-07 05:15 Asia/Tokyo"
    printl(zoned(s "yyyy-MM-dd HH:mm VV"))
    printl(zoned(s P))
    printl(zoned(s "yyyy-MM-dd HH:mm 'VV'"))
}
"""
WARNING = '`zoned` has no time zone here'


def test_pattern_reading_a_zone_does_not_warn(compiler, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    ran = subprocess.run([compiler, path], capture_output=True, text=True, timeout=patience(300), check=False, cwd=tmp_path)
    assert ran.returncode == 0, ran.stderr
    assert ran.stderr.count(WARNING) == 1, ran.stderr
    assert 'main.dewy:6:12: warning: ' + WARNING in ran.stderr
    assert ran.stdout.startswith('2026-11-07T05:15:00+09:00[Asia/Tokyo]\n2026-11-07T05:15:00+09:00[Asia/Tokyo]\n')
