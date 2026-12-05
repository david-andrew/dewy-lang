1 | 10, the number of integers in [0..10) | off-by-one confusion with inclusive vs exclusive ends | 5
2 | 9, the integers 1 through 9 | easy to say 10 or 11; both ends excluded | 5
3 | 10, the span between ends (could be 11 if counting elements) | ambiguous whether it is end minus start or element count; 10 vs 11 | 2
4 | 11, the number of integers in the inclusive range | might be read as 10 (end minus start) | 3
5 | 11, the number of elements 0 through 10 | inclusive end gives 11 not 10 | 5
6 | Loops i from n-1 down to 0, visiting each value once in reverse | the end n is excluded so the first value is n-1, not n | 4
7 | 10, the distance end minus start (or 11 if it counts elements) | length may be geometric extent rather than element count; 10 vs 11 | 2
8 | The range 0..9 iterated in reverse order (9 down to 0) | a reversed range is a new range/iterable, not a number; first value is 9 | 4
9 | 1.0, the width of the real interval from 0.0 to 1.0 | for reals, open or closed ends do not change the width; no element count exists | 4
10 | 9, the count of integers 1..9 (or 10 if it is end minus start) | for integers may be count (9) or extent (10) | 3
11 | 10, the extent end minus start | for integers, excluding both ends means the count is 9, so width 10 differs from the element count | 3
12 | 3, the number of selected elements at positions 2, 3, 4 | positions are zero-based; end 5 is excluded; the 8-element array does not matter | 5
13 | 10, the extent end minus start | an inclusive integer range has 11 elements so width 10 differs from count | 3
14 | The duration finish minus start as a time span | it is a time duration, not an integer count; the unit depends on the time type | 4
15 | 9, the number of integers in the range | could be confused with 10 or 11 | 4
16 | 10, the number of integers 0 through 9 | same as count; no off-by-one | 5
17 | 10, the extent end minus start (or 9 elements) | ambiguous between distance and element count | 2
18 | 1.0, the length of the real interval | the open start does not change it; not an element count | 4
19 | 10, some measure of the range (end minus start, extent) | vague name; could be 10 or 11 | 2
20 | 4, the number of elements 0, 3, 6, 9 | step is 3 and the end 10 is excluded; the last value is 9, so length is 4 not 3 or 4.33 | 4
