# Receiver conditions, round 2: two forms inside the parameter list

Three independent reviewers, given the same neutral brief, compared:

```dewy
pop = (<length >? 0>):>T => items.pop()     # a: a refinement of the instance
pop = (length >? 0):>T => items.pop()       # b: a bare condition
```

| Reviewer | Pick | Confidence |
|---|---|---|
| 1 | b | 4/5 |
| 2 | a | 4/5 |
| 3 | b | 3/5 |

## For (a)
- Every condition today sits in `<…>`: on a type, a field, a result (`):><a <=? c>`), a section. A typeless `<facts>` already exists: `true & <a >? 0>`, `void & <facts>` (LANGUAGE.md ~1772). (a) is that form in the list.
- The bracket marks the restricted predicate sublanguage (no calls, limited arithmetic); a bare expression doesn't signal it.
- A parameter list holds bindings, and the one expression-like item it already takes is a literal that selects an overload: `0 => 0` is `(_:0) => 0` (LANGUAGE.md ~1493). In an `&` family, (b)'s `(length >? 0)` could read as dispatch ("this overload when non-empty") rather than an obligation.
- Someone who has read `string<length >? 0>` can guess `(<length >? 0>)`; one lesson: `<…>` with a comparison is what the caller proves.

## Against (a)
- `<` in a parameter list would mean position-only (`(<value:int>)`), a condition, and less-than; `(<ready>)` is a position-only parameter, not "ready is true".
- `(n:int64 <n <=? length>)` differs from `(n:int64<n <=? length>)` by a space.
- `(<length >? 0>:>T)` in a function type has the shape of `<int64>:>T`; programmers from TypeScript, Rust and Swift read angle brackets as generics.

## For (b)
- Mirrors the type side: `array<int64 length >? 0>` lists arguments then a bare condition; `(n:int64 n <=? length)` lists parameters then a bare condition.
- Preconditions elsewhere are plain booleans (`assert`, `require`, `where`, Eiffel `require`, Ada `Pre`); nothing new to learn.
- Shortest; reads well in hover: `pop(length >? 0):>T`.

## Against (b)
- The first non-parameter item in a parameter list; looks like a call `f(x >? 0)` passing a boolean.
- `(ready)` silently declares a parameter; a boolean field must be written `(ready =? true)`.
- Two spellings for a condition on one parameter (`n:int64 n <=? length` and `n:int64<n <=? length>`); needs a rule.
- Risk of refinements reading as two systems (bracketed on types, bare in lists) unless documented as one idea.

## Shared
- Call-site errors are the same in both: "`q.pop()` needs `q.length >? 0`".
- Conditions that name a parameter already work on that parameter's type; whichever form, keep it for the instance (and, at most, conditions across parameters).
- No reviewer found a third shape inside the list that beats both; a `where`/`requires` keyword would be new syntax.
