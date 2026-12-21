"""Check the compact instruction layout and the raw operand scan after compaction."""
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_instruction_layout_and_compacted_operands(compiler, tmp_path, release):  # noqa: F811
    modules = ('backend_analysis.dewy', 'ir_types.dewy',
               'ir.dewy', 'ir_builders.dewy', 'ir_operands.dewy')
    source = tmp_path / 'compact.jo'
    imports = ''.join(f"use '{ROOT / 'compiler' / name}'\n" for name in modules)
    source.write_text(imports + '''
ir_begin("layout", 0)
loop i in [0..6): vreg(VI)
ir_pos = 12345678
# Start empty so the first emit uses the constructor and later emits write in place.
ir.code = []
loop ty in [-4..6):
    emit(.call, ty, -1, 0, 0, 0, 4294967300)
    ins = ir.code[ir.code.len() - 1]
    assert(int(ins.ty) == ty and ins.pos == ir_pos and ins.imm == 4294967300)
    assert(int(&ins.a) - int(&ins) == INS_A_WORD * size_of(i32))
ir.code = [Ins(.nop), Ins(.select, dst=4, a=1, b=2, c=3, pos=5)]
layouts = ir_operand_layouts()
backend_analyze_straight_compact(ir, layouts, false, false)
assert(ir.code.len() == 1 and ir.code[0].pos == 5)
assert(v_live[1].nuse == 1 and v_live[2].nuse == 1 and v_live[3].nuse == 1)
assert(v_live[4].ndef == 1 and v_live[5].nuse == 0)
''')
    binary = tmp_path / 'compact'
    flags = ['--release'] if release else []
    for cmd in ([compiler, 'build', source, *flags, '-o', binary], [binary]):
        result = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=patience(120))
        assert result.returncode == 0, result.stdout + result.stderr
