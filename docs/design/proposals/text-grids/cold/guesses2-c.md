1 | Stacks rows into a 2-D grid | Does not compile unless proven safe, but uses or_throw so it compiles; if rows don't fit at runtime, the failure is passed on to the caller | 5
2 | Stacks rows into a 2-D grid | Does not compile because rows of different lengths could fail at runtime and no safety proof or error handling is provided | 5
3 | Stacks rows and sums them | Compiles because or_throw handles potential stack failure; if rows don't fit at runtime, stack fails and failure is passed on | 5
4 | Stacks rows into a grid with fallback | Compiles because ?? handles potential failure; if rows don't fit at runtime, it evaluates to empty_grid | 5
5 | Guards row lengths then stacks rows | Compiles because the check proves row lengths match; if rows don't fit at runtime, the guard returns an error | 5
6 | Stacks frames into a cube | Compiles due to or_throw; if frames don't fit at runtime, the failure is passed on | 5
7 | Reshapes values into matrix | Compiles due to or_throw; if values don't fit dimensions at runtime, the failure is passed on | 5
8 | Stacks rows into a typed 2-D char array or ShapeMismatch | Compiles because the error union handles potential failure; if rows don't fit, returns ShapeMismatch | 5
9 | Element-wise equality of char c with '#' | Type: bool, Shape: scalar (or []) | 4
10 | Element-wise equality of string s with '#' | Type: array<bool>, Shape: [length(s)] | 4
11 | Element-wise equality of strings s and t | Type: array<bool>, Shape: [length(s)] | 4
12 | Element-wise equality of array of strings names with string s | Type: array<bool>, Shape: shape of names | 4
