# Advent of Code day 2: notes (David, 2026-12-02)

I'm noticing that a lot of times I want to write a script without writing a main function (i.e. everything in the top level), and there isn't a way to do `or_throw` from the top level, so I am forced to wrap everything in a function. for ergonomics, there should be some way to bail out when the top level script stuff has an error you want to just exit on. perhaps or_throw could just be allowed at top level (since ostensibly it's just getting wrapped in main anyways)? Or brainstorm other better ideas for this

I'm also seeing the syntax highlighting doesn't seem to always be highlighting the correct things, not sure if that had gotten stale or was getting regular updates.


```dewy
Waypoint:type = 'r'|'o'|'y'|'g'|'b'|'v'
waypoints:array<Waypoint> = "roygbv" as array<Waypoint>
```
not really sure what the correct way to do this is, but I want to have a type that is a set of the possible characters, and then a string that is those characters in order

```dewy
Waypoint:type = 'r'|'o'|'y'|'g'|'b'|'v'
waypoints:array<Waypoint> = [loop c in "roygbv" c]
```
this should work since we have the string and can check it, but it says it cannot prove c is one of Waypoint

also I'm not sure if there's a nicer way to just convert a string to an array of a type?


```dewy

Waypoint:type = 'r'|'o'|'y'|'g'|'b'|'v'
waypoints:array<Waypoint> = [loop c in "roygbv" {$runtime_assert c is? Waypoint c}]
let main = () => {
    input = p"input".read_text.trim or_throw
    d = 0
    loop i in 0.. and c in input { 
        $runtime_assert c in? waypoints, "invalid input. provided '{c}' at position ({i}) when expected one of {waypoints}"

    }
}
```
what I really want is a way to check when I load in the input that it only contains letters from Waypoint, and then I want to make the type say input is a string only containing letters from waypoint, so I don't need the runtime assert. not sure if there's support for that yet?


```dewy

Waypoint:type = 'r'|'o'|'y'|'g'|'b'|'v'
waypoints:array<Waypoint> = [loop c in "roygbv" {$runtime_assert c is? Waypoint c}]
$runtime_assert waypoints.length >? 0, "why do I even need this?"
let main = () => {
    input = p"input".read_text.trim or_throw
    d = 0
    loop i in 0.. and c in input { 
        $runtime_assert c in? waypoints, "invalid input. provided '{c}' at position ({i}) when expected one of {waypoints}"
        loop waypoints[d % waypoints.length] not =? c d+=1

    }
}
```
this was complaining about how waypoints.length was not proven to be non-zero... It's literally a compiletime known thing though, and also even the runtime assert wasn't fixing it..




```dewy

Waypoint:type = 'r'|'o'|'y'|'g'|'b'|'v'
waypoints:array<Waypoint> = [loop c in "roygbv" {$runtime_assert c is? Waypoint c}]


let p2 = () => {
    input = p'input'.read_text.trim or_throw
    let counts: dict<Waypoint int> = [loop w in waypoints w->0]
    loop i in input {$runtime_assert i is? Waypoint counts[i]+=1}
}

```
this is complaining about i not being proven to be a valid index for counts... 
it ended up working when I did this:
```dewy
let p2 = () => {
    input = p'input'.read_text.trim or_throw
    let input: array<Waypoint> = [loop i in input {$runtime_assert i is? Waypoint i}]
    let counts: dict<Waypoint int> = [loop w in waypoints w->0]
    loop i in input {
        $runtime_assert i in? counts, "this shouldn't be necessary"
        counts[i]+=1
    }
}
``` 
which is way too much contortion to get the types to stop complaining



```dewy
let p2 = () => {
    input = p'input'.read_text.trim or_throw
    let input: array<Waypoint> = [loop i in input {$runtime_assert i is? Waypoint i}]
    let counts: dict<Waypoint int> = [loop w in waypoints w->0]
    loop i in input {
        $runtime_assert i in? counts, "this shouldn't be necessary"
        counts[i]+=1
    }
    printl"counts={counts}"
    total = 0
    loop (k v) in counts {}
}
```
you should be able to unpack key and value from a dict with `()` (and technically `{}`), not just `[]`


one of the hover messages included this saying `len(counts) not=? 0` was not established. but dewy does not have `len` in the first place. it is always `length`, and there is no free floating function form like that, it is always a member of the container


```dewy
let p2 = () => {
    input = p'input'.read_text.trim or_throw
    let input: array<Waypoint> = [loop i in input {$runtime_assert i is? Waypoint i}]
    let counts: dict<Waypoint int> = [loop w in waypoints w->0]
    loop i in input {
        $runtime_assert i in? counts, "this shouldn't be necessary"
        counts[i]+=1
    }
    printl"counts={counts}"
    total = 0
    i = 0
    loop true {
        $runtime_assert waypoints.length >? 0, "this is dumb that it's needed"
        $runtime_assert waypoints[i % waypoints.length] in? counts, "this is even dumber that it's needed"
        total += counts[waypoints[i % waypoints.length]] * 6
        counts[waypoints[i % waypoints.length]] = 0
        if sum(counts.values) >? 0 break
        old_i = i % waypoints.length
        loop counts[waypoints[i % waypoints.length]] =? 0 i+=5


    }

}
```
for some reason, `total += counts[waypoints[i % waypoints.length]] * 6` suddenly complains about the index to counts not being allowed, but if I comment out loop `counts[waypoints[i % waypoints.length]] =? 0 i+=5`, that complaint goes away. this is really weird.
---
## Follow-up (after seeing the part 2 solution in day02-part2.dewy)

this is fine for now, but it points to some things I want the language to help better with. For one, the Waypoint type and related values. I hate how much you have to repeat yourself. ideally you could just have one "roygbv" and then derive everything else including the types from that. something to the effect of:
```dewy
order = 'roygbv'
Waypoint:type = ... # some sort of way to derive a type from the set oc characters in a string. consider something like `set(order) as type` or something else
```
also I feel like it would be nice to be able to use `text` without having to allocate a separate `program` array, just so the types line up. There should be some way to refine the initial text so that it is known to be a string of only Waypoints
there's also a lot of magic `6` in your version. ideally it would come from `order.length` perhaps with a named constant like `NUM_COLORS = order.length`

Yeah let's allow top level `or_throw`, it's what I naturally was reaching for anyways.
