"""DWARF demand: no line rows, no sections; a module is the user's unless the prelude's."""
from pathlib import Path

import pytest

from tests.selfhost_narrow import compare_narrow
from tests.support import compiler  # noqa: F401
from tests.test_selfhost_dwarf_format import DOUBLED, SETUP

pytestmark = pytest.mark.nightly

STEMS = ('checker_types', 'checker_state', 'source_types', 'elf_format', 'leb128', 'module_paths',
         'json_doc', 'dwarf_format', 'dwarf_output')

# (dw_user_module is the real one here)
DRIVER = SETUP.replace('dw_user_module = (m: int) -> bool: m == 0\n', '') + r'''
struct Module:
    is_prelude: bool
modules: Module[]

main = ():
    reset()
    modules = [Module(is_prelude=true), Module(), Module(is_prelude=true)]
    loop m in [-1, 0, 1, 2, 3]: print(dw_user_module(m))
    sections = dwarf_sections(0x400000, 64, "main.dewy", "test")
    assert(sections.len() > 0, "line rows make sections")
    loop arm0 in [false, true]:
        target_arm64 = arm0
        reset()
        loop section in dwarf_sections(0x400000, 64, "src/prøgram.dewy", "test"):
            print(section.0)
            print(section.1)
    line_rows = []
    print(dwarf_sections(0x400000, 64, "main.dewy", "test").len())
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_dwarf_output_twins(compiler, tmp_path, release):  # noqa: F811
    # (the sections name the working directory; the root is the same on every machine, so their
    # recorded bytes are too. The driver writes nothing.)
    output = compare_narrow(compiler, tmp_path, release, STEMS, DRIVER, driver_doubles=DOUBLED,
                            run_in=lambda: Path(tmp_path.anchor))
    assert output.split()[:5] == [b'false', b'false', b'true', b'false', b'false']
    assert output.rstrip().endswith(b'0')
