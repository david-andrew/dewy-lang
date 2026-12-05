1. `read_grid = ():>array<int length=[side side]> for some side:PositiveInt => …`
   - Meaning: a no-argument function returning a square grid of ints; the side length is not fixed by the signature but is some positive int chosen at return.
   - Who supplies names and when: the function body supplies `side`, when it returns; the caller gets it as an unnamed existential unless it binds it.
   - Safe/unsafe: safe to index within the grid's own side; the caller cannot assume a particular size, and reading a fixed index needs a proof or a check.
   - Confidence: 3/5 (the "for some" clause reads as a type-level existential to a cold reader, but "array" and "PositiveInt" are clear).

2. `read_grid = ():>(array<int length=[side side]> for some side:PositiveInt) | error => …`
   - Meaning: as line 1, but the call can instead return `error`, so the caller must handle a failure case.
   - Who supplies names and when: the function body supplies `side` and the choice of error, at return.
   - Safe/unsafe: safe if the caller handles `error` before using the grid; using the result without a check on the union is the unsafe path the compiler should reject.
   - Confidence: 4/5.

3. `read_grid = ():>(array<int length=[side side]> for some side:int<(>=? 1)>) | error => …`
   - Meaning: same as line 2 with the side bound spelled as a refinement (`int` at least 1, inclusive) instead of `PositiveInt`; the meaning is intended to be identical.
   - Who supplies names and when: the function body supplies `side`, at return; the caller gets an unnamed existential.
   - Safe/unsafe: same as line 2. A cold reader may not see that `int<(>=? 1)>` equals `PositiveInt`, so they may read it as a different or weaker bound (e.g. allowing 0 or negatives), which would be unsafe if they assumed it.
   - Confidence: 2/5 (the refinement syntax is opaque; the reader must work out the bound).

4. `image = ():>array<int length=[rows cols]> for some (rows cols) => …`
   - Meaning: a no-argument function returning an int array of unknown shape, where rows and columns are both chosen at return and need not be equal.
   - Who supplies names and when: the function body supplies `rows` and `cols`, at return; the caller gets them as unnamed existentials.
   - Safe/unsafe: safe to use `rows` and `cols` only through the array's own length; any index math that assumes square or fixed dimensions is unsafe. No `error` path, so no failure handling is forced.
   - Confidence: 4/5.
