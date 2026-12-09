# Advent of Code day 5: notes (David, 2026-12-09)

Solution (parts 1 and 2; the issues came up mostly during part 1): [day05-solution.dewy](day05-solution.dewy).

```dewy
actions:array<():>void> => []
```
dewy doesn't support type annotations for functions?

```dewy
State = [
    current:array<int> = []
    as_number = () => ...
    append = (x:int) => ...
]
```
it's complaining that it thinks I meant to make a range, not the `:`, but I'm trying to do a type annotation. Also it didn't seem to want to let me make an anonymous object. It also didn't seem to like me making it into a plain structural type:
```dewy
State:type = [
    current:array<int> = []
    as_number = () => ...
    append = (x:int) => ...
]
```

I don't think I'm forgetting anything key for making anonymous objects or types, so I think these both should work...


```dewy
State = [
    # let digits:array<int> = []
    digits = array[]
    as_number = () => {}
    append = (x:int) => {}
]
```
oddly, this was suggesting did you mean "Array" with a capital A. but dewy has no separate thing named Array, everything is just array.


```dewy
State = [
    # let digits:array<int> = []
    digits = [0]
    as_number = () => {}
    append = (x:int) => {}
]
```
basicallly I can't believe it wouldn't let me declare digits with an empty array or specify the type as an array or etc. without literally having a zero inside the array. What the heck do I do if I want to start with an empty array?


```dewy
bksps = (digits:array<int length>?0>) => if digits.length =? 1 [0] else digits[..end-1]
```
was telling me it couldn't parse this line. seems like `length>?0` is the problem, though `length>=?1` works... also `length >?0` works....


```dewy
Digits:type = array<int length>=?1>
as_number = (digits:Digits) => [loop pow in 0.. and digit in digits digit*10^pow].sum
as_digits = (x:int base:int<(>?0)>=10):>Digits => if x>?0 [loop x >? 0 (x%base x//=base)] else [0]
mul = (digits:Digits x:int):Digits => as_number(digits) * x |> as_digits
```
something is parsing weird here. it's claiming the `digits:Digits` in the last line looks like I meant to make a range with `..`
seems like actually the problem is that it can't verify that the length of `[loop x >? 0 (x%base x//=base)]` is at least 1, even though at least 1 iteration must happen because x is larger than 0.

Ok so turns out I was missing the `>` in `:>` for `mul`, so that's why that line was weird. And I added a runtime assert on the result of `as_digits` to check that it is at least length 1 (though I don't think that should be necessary). though yeah the error message wasn't really helpful



```dewy

actions_lines = p'input'.read_text.trim.split' ' or_throw
actions:array<(Digits):>Digits> = [
    loop line in actions_lines {
        if '*' in? line {
            $runtime_assert line.length =? 4
            @mul(x=int(line[2]) or_throw)
        }
        if '/' in? line {
            $runtime_assert line.length =? 4
            x = int(line[2]) or_throw
            $runtime_assert x >? 0  # technically since we're only taking a single digit from the line and converting it to int, it has to be positive. but it complained when I did `x not=? 0`
            @div(x=x)
        }
        if '>' in? line {
            $runtime_assert line.length =? 6
            @A2B(
                target=int(line[1]) or_throw
                replacement=int(line[4]) or_throw
            )
        }
        if 'oct' in? line @oct
        if 'bksps' in? line @bksps
        # $runtime_assert line.startswith'[' and line.endswith']' and line.length >? 2
        # inner = line[1..end-1]
        # inner[0]

    }
]
```
here it was complaining when I didn't have `else` for each of the following ifs. But only after I added the bksps line. but frankly this should work fine

```dewy
set[loop aᵢ in actions loop aⱼ in actions loop aₖ in actions [0] |> aᵢ |> aⱼ |> aₖ |> as_number].sum
```
sets should support `.sum` and related. I think perhaps most containers should support those methods. perhaps even iterables and ranges and others?



really wishing I had ability to do the equivalent of `python -i` (i.e. execute my script and then drop me into the repl with everything it declared/did already)
also wish I had some sort of like pdb.set_trace() equivalent where it would drop me into the repl at that point with that stuff
---> technically I presume breakpoints and debugger stuff could do that, but it wasn't really working with my editor when I tried, and I hate flaky debugger setup; it's the absolute worst programmer ergonomics
