1 | 2-D, 480×640 (same shape as img), all zeros, numeric (probably the default number type, int or float) | `img.length` is ambiguous for a 2-D array: could be the shape [480 640], the row count 480 (Python len), the largest dimension 640 (MATLAB length), or the total count 307200; a 1-D result is equally plausible | 2
2 | 2-D, h×w, every element the int 0 | `length=` taking a list of sizes reads as "shape"; "length" for a multi-dimensional size is a little odd | 4
3 | 1-D of n elements, each element the 2-element array [0 0] of ints (effectively n×2) | could instead mean the 2-D shape [0 0] filled with n, or n copies concatenated into 2n zeros; which argument is the value vs the size is only clear by position | 3
4 | 2-D, h×w, all int64 zeros | the shape comes from the type annotation with `zeros()` taking no arguments; nice but relies on inference from the declared type | 4
5 | 2-D, h×w, all zeros (default numeric type) | square brackets instead of a call: looks like indexing or a type parameter on `zeros`; unclear whether this is a call or a different construct | 3
6 | 2-D, h×w, elements taken from xs in order (row-major presumably), same numeric type as xs | whether it copies or views xs, and row- vs column-major order, are unstated | 4
7 | 2-D, h×w, every element the int 0 | positional: first arg value, second arg shape; could be confused with line 3 where a bracketed first arg was the value | 4
8 | 1-D, n elements, all zeros (default numeric type) | none much; `[n]` as a 1-element shape list | 4
9 | same shape as img (my guess 2-D 480×640, per line 1), every element the boolean false | inherits the `img.length` ambiguity from line 1 | 3
10 | 2-D, h×w, every element the int 0 | `dims=` could be read as "number of dimensions" rather than sizes, but a list makes it sizes | 4
11 | 2-D, h×w, all zeros (default numeric type) | same as line 2 naming; fine | 4
12 | 2-D, h×w, each element the pair [0 0] of ints (effectively h×w×2) | ambiguous whether the result is a 2-D array of pairs or a 3-D h×w×2 array; also whether [0 0] is the value or the shape | 3
13 | 2-D, h×w, every element 0 with element type 0|1 (a bit/binary type) | `fill(0)` with no size relies on the annotation; 0 must be checked as a member of 0|1 | 4
14 | 3-D, 2×3×4, random numbers (probably floats uniform in [0,1)) | could instead mean pick a random element from [2 3 4] or 3 random values; distribution and element type unstated | 3
15 | 2-D, h×w, every element the int 0 | sizes passed as separate trailing arguments rather than a list; inconsistent with the other forms but clear | 4
16 | 2-D, h×w, elements from xs in order, same type as xs | `length=` as shape again; copy vs view unstated | 4
17 | 2-D, h×w, all zeros (default numeric type) | none | 5
18 | 1-D, n elements, every element the boolean false | none | 5
