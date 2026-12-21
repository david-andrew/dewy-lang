"""Back edges in compiler/x64_emit.dewy skip leading comparison padding."""
import subprocess

from tests.support import ROOT, compiler
from tests.waiting import patience


def test_loop_comparison_target(compiler, tmp_path):
    source = tmp_path / 'loop_padding.jo'
    modules = ('main.jo', 'x64.dewy', 'ir.dewy', 'x64_emit.dewy', 'x64_allocate.dewy',
               'x64_encode.dewy', 'backend_analysis.dewy', 'ir_types.dewy')
    source.write_text(''.join(f"use '{ROOT / 'compiler' / name}'\n" for name in modules) + '''
ir.code = [Ins(.if_, a=0), Ins(.call), Ins(.call), Ins(.call), Ins(.end)]
x64_emitter_ir(&ir)
xctl_grow()
x_branch_pos = 0
x_loop_depth = 1
loop release in [true, false]:
    xe_opt_release = release
    loop depth in [0, 1]:
        loop start in [22, 23]:
            code = []
            nop_pad(23)
            x_padding_floor = 23
            xctl_n = depth + 1
            xctl_p[0].kind = 1
            xctl_p[0].start = start
            xctl_p[1].kind = 0
            xctl_p[1].start = 23
            cmp_branch_pad(9)
            b(0x39); b(0xC0)
            branch_target_fix(-1, depth)
            target = if release and start == 23: 32 else: start
            print("{code.len()} {int(code[34])} {int(code[35]) + 36 - 256 - target}")
''')
    binary = tmp_path / 'loop_padding'
    built = subprocess.run([compiler, 'build', source, '-o', binary],
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.splitlines() == ['36 235 0'] * 8
