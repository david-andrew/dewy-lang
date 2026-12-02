# Advent of Code day 1: notes (David, 2026-12-01)

> note: "might be nice" means consider this, do a brainstorming pass, etc. Otherwise stuff is me saying how dewy should be (i.e. no brainstorming pass/discussion needed)


```dewy
let main = () => {
    lines = p"input".read_text
        .split'\n' or_throw
    loop line in lines print"{line}, "
}
```
this should be allowed. dewy is generally not whitespace sensitive in most cases, so here the `.` on the next line after `read_text` is still part of that expression. it shouldn't matter if `.split` comes on the same line or has a newline between it or any other whitespace



`to_int` probably should be more like `int.parse` or something under `int`


might be nice to have something like `or_break`, and `or_continue` as a way to bail out of iterations that aren't good



```dewy
let main = () => {
    counts: dict<int int> = []
    loop line in  p"input".read_text.trim.split'\n' or_throw {
        value = to_int(line) or_throw
        printl"'{line}': {value}"
    }
}
```
the `counts: dict<int int> = []` line fails because it's missing the `let`. I think the current should be allowed (dewy's rule is if the value doesn't exist in the scope, it acts like let. if the value does exist in scope, it acts like trying to update it)



the function descriptions from the LSP leaves a bit to be desired. e.g. trying to figure out how to sort a dictionary's keys by the values, `counts.keys.sorted` wasn't giving back information about how `key` (and other parameters) wasn't easily discoverable. 



might be nice to be able to return anonymous errors without having to name a new one?

uniform function call syntax is excellent!


```dewy
result = prod(best)
```
`prod` should support ints as well. also consider calling it `product`?



```dewy
let A = () => {
    let counts: dict<int int> = []
    loop line in  p"input".read_text.trim.split'\n' or_throw {
        value = to_int(line) or_throw
        if value not in? counts counts[value] = 0
        counts[value] += 1
    }
    # if counts.length <? 3 return "error not enough numbers in list"
    $runtime_assert counts.length >=? 3, "not enough values in counts to take top 3. counts={counts}"
    printl"counts: {counts}"
    best = counts.keys.sorted(key=k=>counts[k] reverse=true)[..3)
    result = best.reduce(1 (a b)=>a*b)
    printl"result={result}"
}


let B = () => {}

let main = () => {
    A()
    B()
}
```
this was complaining about how A could be void or some error kind which would be ignored. I think it should probably be a warning rather than a hard error. only error if opting into a stricter mode/metatag




```dewy
let get_counts = () => {
    let counts: dict<int int> = []
    loop line in  p"input".read_text.trim.split'\n' or_throw {
        value = to_int(line) or_throw
        if value not in? counts counts[value] = 0
        counts[value] += 1
    }
    $runtime_assert counts.length >=? 3, "not enough values in counts to take top 3. counts={counts}"
    return counts
}
let p1 = () => {
    counts = get_counts or_throw
    best = counts.keys.sorted(key=k=>counts[k] reverse=true)[..3)
    result = best.reduce(1 (a b)=>a*b)
    printl"result={result}"
}
```

this wasn't propagating how get_counts returned a dictionary with at least 3 elements. I think the type/fact inference system should be nice enough to propagate that fact
similarly this kind of function guard wasn't working either:
```dewy
let get_counts = () => {
    let counts: dict<int int> = []
    loop line in  p"input".read_text.trim.split'\n' or_throw {
        value = to_int(line) or_throw
        if value not in? counts counts[value] = 0
        counts[value] += 1
    }
    return counts
}
check_length = (counts:dict<int int>) => $runtime_assert counts.length >=? 3, "not enough values in counts to take top 3. counts={counts}"

let p1 = () => {
    counts = get_counts or_throw
    check_length(counts)
    best = counts.keys.sorted(key=k=>counts[k] reverse=true)[..3)
    result = best.reduce(1 (a b)=>a*b)
    printl"result={result}"
}
```