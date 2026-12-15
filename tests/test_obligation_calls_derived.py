"""facts_lifecycle fact_lib_obliged and facts_slice_prep fsp_lib_classify: the obligation
recognisers are the one list of library calls with an obligation, so a call one accepts is
analysed whether or not facts_slice_prep's hand list of modelled calls names it. The wrapping
power, `__dewy_policy_power`, is deliberately left off that list: its exponent is still proved."""
import re
import subprocess

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


def test_the_wrapping_power_is_not_in_the_hand_list():
    source = (ROOT / 'compiler' / 'facts_slice_prep.dewy').read_text()
    listed = source[source.index('fsp_is_special_name=('):source.index('fsp_lib_classify=(')]
    assert '__dewy_policy_power' not in listed
    assert re.search(r'fsp_is_special_name\(.*\) or fact_nd_call\(n\) not=\? 0', source)
    assert 'fact_lib_obliged(n true)' in source


def test_an_unlisted_obligation_call_is_still_proved(compiler, tmp_path):  # noqa: F811
    program = tmp_path / 'power.dewy'
    program.write_text("power = (b:int64<overflow='wrap'> k:int64):>int64<overflow='wrap'> => b ^ k\n"
                       'main = () => printl(power(3 args.length - 2))\n')
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode != 0
    assert 'cannot prove the exponent is >= 0' in result.stderr, result.stderr
    program.write_text("power = (b:int64<overflow='wrap'> k:int64):>int64<overflow='wrap'> => if k >=? 0 { b ^ k } else { 0 }\n"
                       'main = () => printl(power(3 args.length - 2))\n')
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode == 0, result.stderr
