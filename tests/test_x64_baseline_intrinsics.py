import subprocess

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience


def test_x64_baseline_json_fmt_matches_release(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'json_fmt.dewy'
    source.write_text('''$runtime_checks

Color:type='red' | 'green' | 'blue'
Boxed:type=[label:string next:Boxed?=none score:float32=1.5]
Pair:type=[a:int64 b:float64]
Nested:type=[node:Boxed]
Item:type='empty' | Pair | Nested
Payload:type=[id:int64 tag:Color pair:[int64 string] item:Item choice:int64 | string | float64 node:Boxed]

main=():>void=>{
    let b=Boxed[label="leaf" next=Boxed[label="child" score=2.25] score=0.5]
    let p1=Payload[id=7 tag='green' pair=[42 "hi"] item=Pair[a=3 b=4.5] choice="text" node=b]
    let p2=Payload[id=8 tag='blue' pair=[9 "ok"] item=Nested[node=b] choice=3.25 node=Boxed[label="solo"]]
    let p3=Payload[id=9 tag='red' pair=[0 "z"] item='empty' choice=123 node=Boxed[label="none"]]
    printl"{p1}"
    printl"{p2}"
    printl"{p3}"
    printl"{to_json(p1)}"
    printl"{to_json(p1 2)}"
    printl"{to_json(p2)}"
    printl"{to_json(p3)}"
}
''')
    default_bin = tmp_path / 'jf_default'
    release_bin = tmp_path / 'jf_release'
    for binary, flags in [(default_bin, []), (release_bin, ['--release'])]:
        built = subprocess.run([compiler, 'build', source, '-o', binary, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([default_bin], capture_output=True, text=True, timeout=patience(10))
    r_rel = subprocess.run([release_bin], capture_output=True, text=True, timeout=patience(10))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert '"label":"child"' in r_def.stdout
    assert '"empty"' in r_def.stdout


def test_x64_baseline_jo_enum_fixed_json_fmt_matches_release(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'jo_enum.jo'
    source.write_text('''enum Kind:
    Empty
    Two(int, f64)
    Three(str, f32, bool)

enum Code:
    Low = 10
    High = 500

struct Wrap:
    k: Kind
    c: Code
    t: (int, f32)
    arr: int[3]

main = ():
    fx: int[3] = [10, 20, 30]
    a = Wrap(Kind.Two(3, 4.5), Code.High, (7, f32(1.25)), fx)
    b = Wrap(Kind.Empty, Code.Low, (0, f32(0.5)), fx)
    c = Wrap(Kind.Three("hi", f32(2.5), true), Code.Low, (9, f32(3.5)), fx)
    print("{a}")
    print("{b}")
    print("{c}")
    print(to_json(a))
    print(to_json(a, 2))
    print(to_json(b))
    print(to_json(c))
''')
    default_bin = tmp_path / 'je_default'
    release_bin = tmp_path / 'je_release'
    for binary, flags in [(default_bin, []), (release_bin, ['--release'])]:
        built = subprocess.run([compiler, 'build', source, '-o', binary, *flags],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
    r_def = subprocess.run([default_bin], capture_output=True, text=True, timeout=patience(10))
    r_rel = subprocess.run([release_bin], capture_output=True, text=True, timeout=patience(10))
    assert r_def.returncode == 0, r_def.stderr
    assert r_rel.returncode == 0, r_rel.stderr
    assert r_def.stdout == r_rel.stdout
    assert 'Two(3, 4.5)' in r_def.stdout
    assert '"Two":[3,4.5]' in r_def.stdout
    assert '"arr":[10,20,30]' in r_def.stdout
    assert '"High"' in r_def.stdout
