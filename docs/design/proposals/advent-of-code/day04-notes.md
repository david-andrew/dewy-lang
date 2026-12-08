# Advent of Code day 4 part 1: notes (David, 2026-12-07)

Solution (parts 1 and 2; part 2 raised no new issues): [day04-solution.dewy](day04-solution.dewy).

```dewy
minprogsize = line:string => {}
```
I believe actually as part of my old specification of the language, I allowed omitting the parenthesis for a function signature with a single type-annotated argument, but it seems to not be allowed. unless there's some precedence issue I'm forgetting


```dewy
minprogsize = (line:string) => {
    loop size in 1..
        pattern = [loop _ in 1..size "?"]
        loop i in 0,size.. {}
}
```
this is complaining about size, the language extension is calling it some kind of function? "'size' needs arguments: call it, `size(...)`, or write `@size` for the function itself" though actually I realize I forgot the `{}` to wrap the outer loop since it has multiple expressions. though the error I saw was pretty cryptic. it should have said something more like size does not exist in this scope. Or is size some predefined function? I feel like this is why I want to tend to not let functions live in the top level unless there's good reason


```dewy
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size.. and i <? line.length {
            loop p in pattern and c in line[i..] {}

        }
    }
}
```
This is complaining that the `i` in `line[i..]` could possibly be negative. even though we know that `size` is positive, and `i` goes from zero up with a positive step of `size`


```dewy
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size.. and i <? line.length {
            $runtime_assert i>=?0
            loop p in pattern and c in line[i..] {}

        }
    }
}
```
This error message from the language extension is really cryptic/hard to understand:
"calling `open_range_value` may panic (open_range_value: panic "range exhausted its integer type" at lib/std/dewy_ranges.jo:87:28), and this scope has no runtime checks (no traps): prove what it checks before the call (a guard, a refined parameter, or a form that returns the failure as a value), or opt in by writing `$runtime_checks` at the top inside this function or block"


```dewy
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size..int64.max and i <? line.length {  #it's dumb i had to set the upper bound as int64.max
            if i<?0 return error"impossible value for i"
            loop i₀ 0.. and p in pattern and c in line[i..] {
                if p is? none {}
                if p isnt? none and  break
            }

        }
    }
}
```
it's complaining that the `loop` in `loop i₀ 0.. and p in pattern and c in line[i..] {` is being used as a value/not supported.. I realize I forgot the `in` between i_0 and 0.., but I wonder if we can do better on the error message here. Also are there not more subscripts e.g. more letters? I wanted to do `i_p`. Also I notice in the syntax highlighting, the subscript is not colored with the identifier color (it looks just white)


```dewy
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    $sizes_loop
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size..int64.max and i <? line.length {  #it's dumb i had to set the upper bound as int64.max
            # if i<?0 return error"impossible value for i"
            loop @p in pattern and c in line[i..] {
                if p is? none p = c
                if p not=? c continue $sizes_loop
            }

        }
    }
}
```
"a mutable element (`@x in xs`) combines with counters from 0 and conditions over one array (`loop i in 0.. and @x in xs`); write other combinations as separate loops"
This is complete BS, there is absolutely no reason dewy should restrict what kinds of combinations can be used with a mutable element.


```dewy
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    $sizes_loop
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size..int64.max and i <? line.length {  #it's dumb i had to set the upper bound as int64.max
            # if i<?0 return error"impossible value for i"
            # loop @p in pattern and c in line[i..] {
            loop i₀ in 0.. and p in pattern and c in line[i..] {
                if p is? none pattern[i₀] = c
                if p not=? c continue $sizes
            }

        }
    }
}
```
This is saying `p not=? c` doesn't work because it cant compare a `color?` with a string, even though colors are literally just a set of strings, or none.


```dewy
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    $sizes_loop
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size..int64.max and i <? line.length {  #it's dumb i had to set the upper bound as int64.max
            # if i<?0 return error"impossible value for i"
            # loop @p in pattern and c in line[i..] {   #annoyed I can't do it this way
                # if p is? none p = c
            loop i₀ in 0.. and pc in pattern and c in line[i..] {
                if c =? '?' let c = none
                if c isnt? color and c isnt? none return error'unexpected value in line: {c}'
                if pc is? none pattern[i₀] = c
                if pc not=? c continue $sizes_loop
            }
        }
    }
}
```
having a really hard time to check if the character pulled from the string is a valid color char or none...


```dewy
# not happy having to type out roygbv twice. should be derivable from a single source
const colors:array<color> = [loop c in "roygbv" {$runtime_assert c is? color c}]
color:type = 'r'|'o'|'y'|'g'|'b'|'v'

minprogsize = (line:string) => {
    $sizes_loop
    loop size in 1.. {
        pattern: array<color?> = [loop _ in 1..size none]
        loop i in 0,size..int64.max and i <? line.length {  #it's dumb i had to set the upper bound as int64.max
            # if i<?0 return error"impossible value for i"
            # loop @p in pattern and c in line[i..] {   #annoyed I can't do it this way
                # if p is? none p = c
            loop i₀ in 0.. and pc in pattern and c in line[i..] {
                if c =? '?' let c = none
                if c not in? colors and c isnt? none return error'unexpected value in line: {c}'
                if pc is? none pattern[i₀] = c
                if pc not=? c continue $sizes_loop
            }
        }
    }
}

main = () => {
    lines = p'input'.read_text.trim.split'\n' or_throw
    $runtime_assert lines.length >? 100
    printl'{lines[..10]}'
}
```
`if c not in? colors and c isnt? none` seems to believe that c cannot be none even though the line above sets it to none in some cases. Also this would be a great case for having a sort of restricted string type, in this case I'd want to say that all strings in lines are just the characters `roygbv?` so I don't have to do this extra error checking in the loop. I wasn't sure if any of that restricted alphabet/pattern/etc. or refined string type was supported yet or not and what the syntax is/would be.


in addition to having support for total dicts, there should be total sets. though honestly this largely just comes up because I'm looking for workarounds to the fact it won't let me check if at runtime some string is actually some narrower type/enumeration/etc. (which should just work)


```dewy
main = () => {
    minprogsize'?rv'
    minprogsize'o??v???y'
}
```
(with the solution's `minprogsize`) before I put that return error on the last line of the function, it was giving me a pretty cryptic error message "function must return a value of type int64 on all paths", but it didn't have any sort of hint where things weren't being returned vs where things did
