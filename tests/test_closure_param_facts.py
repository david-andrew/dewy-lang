"""Making a closure runs none of its parameters. Where types with lifecycle hooks are in play
(a `Mutex`), the facts read a closure's captures where it is made
(compiler/facts_capture.dewy fc_lambda_handle); a parameter is a declaration there, not an
expression, so it no longer falls to the opaque fallback that forgets every local. A
`parallel` loop's body, a closure, keeps the lengths it cannot change. A closure that
changes a captured array still makes the facts forget it, where it is made and where it
is called.
"""
import subprocess

from tests.support import compiler


def run(compiler, tmp_path, source):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


def accepted(compiler, tmp_path, source, out):
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == out


def rejected(compiler, tmp_path, source, words):
    result = run(compiler, tmp_path, source)
    assert result.returncode != 0, result.stdout
    assert words in result.stderr, result.stderr


def test_parallel_range_keeps_other_lengths(compiler, tmp_path):
    accepted(compiler, tmp_path, '''main=()=>{
let m=mutex(1)
let ys=[1 2 3]
parallel x in [0..3) {
    let k=x*2
}
let h=@(m.lock())
h+=0
printl(ys[2])
}
''', '3\n')


def test_parallel_locks_keep_the_array_length(compiler, tmp_path):
    accepted(compiler, tmp_path, '''main=()=>{
let xs=[mutex(1) mutex(2) mutex(3)]
parallel i in [0..3) {
    let b=@(xs[i].lock())
    b+=1
}
let h=@(xs[2].lock())
printl(h)
}
''', '4\n')


def test_plain_closure_keeps_lengths(compiler, tmp_path):
    accepted(compiler, tmp_path, '''main=()=>{
let m=mutex(1)
let xs=[1 2 3]
let f=(k:int)=>k+1
let h=@(m.lock())
h+=0
printl(xs[2] f(1))
}
''', '3 2\n')


def test_closure_that_clears_a_capture_forgets_it_when_called(compiler, tmp_path):
    rejected(compiler, tmp_path, '''main=()=>{
let m=mutex(1)
let xs=[1 2 3]
let f=($capture @xs)=>{xs.clear()}
f()
let h=@(m.lock())
h+=0
printl(xs[0])
}
''', 'p.dewy:8:8: error: cannot prove index is in bounds: `xs[0]` needs `xs.length >? 0`')


def test_closure_that_clears_a_capture_forgets_it_when_made(compiler, tmp_path):
    rejected(compiler, tmp_path, '''main=()=>{
let m=mutex(1)
let xs=[1 2 3]
let f=($capture @xs)=>{xs.clear()}
let h=@(m.lock())
h+=0
printl(xs[0])
f()
}
''', 'p.dewy:7:8: error: cannot prove index is in bounds: `xs[0]` needs `xs.length >? 0`')
