"""Scalar lexer dispatch stays identical at every bounded punctuation prefix."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core import lexer_span_helpers
from tests.waiting import patience


@pytest.mark.parametrize('release', [
    pytest.param(False, id='False', marks=pytest.mark.core_quick),
    pytest.param(True, id='True', marks=pytest.mark.nightly),
])
def test_punctuation_dispatch(compiler, tmp_path, release):
    source = tmp_path / 'punctuation.jo'
    source.write_text(lexer_span_helpers(compiler, tmp_path) + '''
main = () -> int:
    # Every operator spelling, every truncated prefix, and every next byte.
    # Longer spellings continue through the reference scanner. The next byte
    # is deliberately outside stop in the truncated cases.
    loop code in [1..int(DewyToken.multiply_apply)):
        word = dn_token_text(DewyToken(code))
        if len(word) == 0 or dn_ident_start(word[0]): continue
        # (`!` is a name character beside a name, `n!`, `!x`: tests/cases/bang_names)
        if word == "!": continue
        loop following in [0..256):
            text = word + chr(following)
            files = [SrcFile(path = "punct.dewy", src = text, is_dewy = true)]
            loop stop in [1..len(word) + 1):
                expected = dx_symbol(data(text), 0, stop)
                loop intern_names in [false, true]:
                    ts = dn_lex(0, 0, stop, intern_names)
                    assert(ts[0].symbol == expected)
                    assert(ts[0].start == 0)
                    assert(ts[0].stop == len(dn_token_text(expected)))
            # Include a following punctuation in the span (a byte from 128 would have to be
            # part of a name character: the Greek letter below is).
            if following == 61 or following == 63 or following == 62:
                expected = dx_symbol(data(text), 0, len(text))
                ts = dn_lex(0, 0, len(text))
                assert(ts[0].symbol == expected)
                assert(ts[0].stop == len(dn_token_text(expected)))
        # A following Greek letter is a name of its own, after a name's end.
        text = word + "α"
        files = [SrcFile(path = "punct.dewy", src = text, is_dewy = true)]
        expected = dx_symbol(data(text), 0, len(text))
        ts = dn_lex(0, 0, len(text))
        assert(ts[0].symbol == expected)
        assert(ts[0].stop == len(dn_token_text(expected)))
    42
''')
    binary = tmp_path / 'punctuation'
    built = subprocess.run([compiler, 'build', source, *(['--release'] if release else []), '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 42, ran.stdout + ran.stderr
