1 | 10: the count of integers in the range (0 through 9) | reading it as 11 by forgetting the round bracket excludes 10, or thinking of it as a distance rather than a count | 5
2 | A type rather than a value: the type of real numbers x with 0 <= x < 10 (capitalised, so I read it as a type name applied to bounds); could instead be a compile error if only lowercase `interval` exists | confusing it with lowercase `interval[0..10)`, or expecting it to be an iterable integer range | 2
3 | 10: the size of the continuous real interval from 0 to 10, upper bound minus lower bound | expecting a count of integers (10 or 9), or thinking the open end makes it slightly less than 10 | 4
4 | true: both integer ranges hold exactly the integers 0 through 9 | assuming the comparison is structural (bounds and bracket kinds) and so false | 4
5 | Compile error, I think: a continuous interval has no order to walk in, so there is nothing to reverse; if allowed, it would be the same set described from 10 down to 0, i.e. (10..0] | expecting a countdown 9, 8, ... 0 as with an integer range | 2
6 | 10: the distance between the bounds of the real interval, the same as its measure | expecting a count of integers, or 9 because 10 is excluded | 4
7 | An interval of real numbers 0.0 <= x < 10.0, not a countable sequence, because the bounds are floats; possibly a compile error asking for an explicit step or `interval` | looping over it and expecting 0.0, 1.0, ... 9.0 | 2
8 | The sequence 9, 8, 7, ... 0: the same ten integers in descending order | expecting it to start at 10, or to become (10..0] and so run 10 down to 1 | 5
9 | The open real interval 0 < x < 10 (measure 10), converting the integer range to a continuous interval with the same bounds and brackets | the integer range holds 1..9, so one might expect the interval [1..9] with measure 8 instead; also the leading parens look like plain grouping | 3
10 | Compile error, I think: an interval has a measure or width, not a length (length is a count of elements, which is infinite here); if it is allowed, 10 | expecting 11 as for the integer range `[0..10]` | 2
11 | false: the range holds only the integers 0 through 9, and 3.14159 is not one of them (could instead be a compile error for testing a real against an integer range) | expecting true because 3.14159 lies between 0 and 10 | 3
12 | true: 5 is a real number with 0 <= 5 < 10 | little; perhaps wondering whether an integer can be tested against a real interval | 5
13 | A duration equal to finish minus start: the amount of time the interval covers | expecting a plain number or a count of ticks; unsure of the unit; note it needs no `interval` prefix because times are not integers | 4
14 | Compile error: a continuous interval has uncountably many values and no step, so it cannot be looped over | expecting the body to run once with x = 0, or to behave like the integer range `[0..1)` | 4
15 | false: these are different sets of reals (9.5 is in the first and not the second) | expecting true by analogy with the integer ranges in line 4 | 4
16 | true: 3.14159 is a real number with 0 <= 3.14159 < 10 | little; contrast with line 11, where the integer range gives false | 5
17 | The open real interval 0 < x < 10, excluding both ends, with measure 10 | reading it as a function call `interval(...)` taking a range argument, or as the integers 1 through 9 | 4
18 | 9: the count of integers strictly between 0 and 10 (1 through 9) | answering 10 or 11, or reading the round brackets as ordinary grouping parentheses | 4
19 | 11: the count of integers from 0 through 10 inclusive | answering 10 by the usual half-open habit or by computing 10 - 0 | 5
