"""compiler/driver_flags.dewy: the run's command-line selections start off, and a phase that
imports them sees what the driver set."""
import shutil
import subprocess

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


def test_driver_flags_defaults_and_shared_writes(compiler, tmp_path):
    shutil.copy(ROOT / 'compiler/driver_flags.dewy', tmp_path / 'driver_flags.dewy')
    (tmp_path / 'phase.dewy').write_text(
        'from p"driver_flags.dewy" import (repl_image img_text_addr build_output)\n'
        'phase=():>string=>"{repl_image} {img_text_addr} {build_output}"\n')
    source = tmp_path / 'main.dewy'
    source.write_text(
        'from p"driver_flags.dewy" import (DEWY_CORE_VERSION dump host_ir debug_info debug_vars exit_codes_only\n'
        '    timing build_output lower_only repl_image bp_image bss_reserve img_text_addr img_ro_addr img_data_addr)\n'
        'from p"phase.dewy" import phase\n'
        'main=():>void=>{\n'
        '    printl(DEWY_CORE_VERSION)\n'
        '    printl([dump host_ir debug_info debug_vars exit_codes_only timing lower_only repl_image bp_image])\n'
        '    printl([bss_reserve img_text_addr img_ro_addr img_data_addr] build_output.length)\n'
        '    repl_image=true\n'
        '    img_text_addr=4096\n'
        '    build_output="game"\n'
        '    printl(phase())\n'
        '}\n')
    binary = tmp_path / 'flags'
    subprocess.run([compiler, 'build', source, '-o', binary], check=True, timeout=patience(60))
    output = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30)).stdout
    assert output.splitlines() == ['0.0.0-dev', '[false false false false false false false false false]',
                                   '[0 0 0 0] 0', 'true 4096 game']
