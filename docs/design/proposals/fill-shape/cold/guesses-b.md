1 | `a` is 1-D, length img.length (480 if that means rows, 307200 if it means total elements); all elements 0, int | `img.length` could mean either row count or total size; the result shape depends on that | 3
2 | `a` is 2-D, h rows by w columns; all elements 0, int | `length=` takes an array, so it means shape, not a count | 4
3 | `a` is 2-D, n by 2 (each element is the array [0 0]); element type int | fill value is a 2-element array, so the shape is unclear; could also be read as a 3-D or other shape | 2
4 | `a` is 2-D, h by w; all elements 0, int64; type annotation given | `zeros()` takes no arguments, so the shape comes only from the annotation's `length=` option | 4
5 | `a` is 2-D, h by w; all elements 0, int | square brackets instead of parens; could be read as a type or generic argument rather than a shape argument | 3
6 | `a` is 2-D, h by w; elements are the values of xs (number type), taken in order | reshape of xs, which has h*w elements; the shape is given as a positional array | 4
7 | `a` is 2-D, h by w; all elements 0, int | fill with a positional shape array | 4
8 | `a` is 1-D, length n; all elements 0, int | square brackets around one argument; `[n]` is a plain array literal, not a shape | 4
9 | `a` is 1-D, length img.length (480 or 307200 depending on what length means); all elements false, bool | same `img.length` ambiguity as line 1; second argument is a scalar, so it is a count, not a shape | 3
10 | `a` is 2-D, h by w; all elements 0, int | `dims=` is a named option that takes an array | 4
11 | `a` is 2-D, h by w; all elements 0, int | `length=` named option given an array, so it means shape | 4
12 | `a` is 3-D, h by w by 2 (or 2-D h by w of 2-element arrays); elements 0, int | fill value is an array and shape is an array; unclear whether the value is broadcast or nested | 2
13 | `a` is 2-D, h by w; all elements 0, type 0|1 (only 0 is ever stored) | shape comes from the annotation's `length=`, and fill(0) gives no shape; the element type is a constrained int | 4
14 | `a` is 3-D, 2 by 3 by 4; elements are random numbers, probably float in [0,1) | range and element type of rand are not stated in the snippet | 4
15 | `a` is 2-D, h by w; all elements 0, int | h and w are two separate positional arguments, not an array; surprising, since a space-separated list could also be read as extra fill arguments | 3
16 | `a` is 2-D, h by w; elements are the values of xs (number type), taken in order | reshape of xs with the shape given as a named `length=` option | 4
17 | `a` is 2-D, h by w; all elements 0, int | none; the most ordinary reading | 5
18 | `a` is 1-D, length n; all elements false, bool | none beyond the scalar-count reading | 3
