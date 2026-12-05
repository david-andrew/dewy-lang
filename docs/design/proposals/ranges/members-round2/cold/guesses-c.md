1 | 10: the number of integers in the range (0 through 9) | on a range of reals a count has no finite answer, so it may be an error or infinite there | 5
2 | 9: the number of integers in the range (1 through 9), both ends excluded | forgetting that both round brackets drop an end, and answering 10 or 11 | 4
3 | 10: the distance from the low end to the high end (10 - 0) | reading it as the number of values, 11 | 3
4 | 11: the number of values in the range (0 through 10) | reading it as the extent, 10; "size" doesn't say whether it counts values or measures distance | 3
5 | 11: the number of integers in the range (0 through 10) | off by one for anyone used to half-open ranges, who would expect 10 | 5
6 | the body runs n times with i going n-1, n-2, ..., 0 | expecting it to start at n, or expecting an empty loop because the ends are swapped without a negative step | 5
7 | 11: the number of values, as with an array's length | it could just as well be 10, the length of the interval from 0 to 10; I can't tell which from the name | 2
8 | a range giving 9, 8, ..., 0: the same values in the opposite order | thinking the brackets stay in place and it becomes [10..0), which would include 10 and drop 0 | 4
9 | 1.0: the size of the interval, high end minus low end | none really; brackets don't change it for reals | 5
10 | 9: the number of integers (1 through 9), if length counts values | it could be 10 as the interval's length, or 8 by a mistaken double exclusion; ambiguous | 2
11 | 10: high end minus low end, whatever the brackets | expecting 9 (the count) or thinking the excluded ends shrink it | 4
12 | 3: the number of elements selected (positions 2, 3, 4) | reading it as xs[(2..5).length], or expecting 4 by including position 5 | 5
13 | 10: high end minus low end | expecting 11, the number of integers | 4
14 | the duration finish - start, as a time span | expecting a count of ticks or seconds as a bare integer; the unit is unclear | 4
15 | 9: the number of integers (1 through 9) | reading it as the extent, 10 | 3
16 | 10: both the number of integers (0 through 9) and the distance 10 - 0, so either reading agrees | it hides which meaning length has, so the same code goes wrong on [0..10] or (0..10) | 4
17 | 10: the distance between the two ends, whatever the brackets | expecting 9, the number of integers | 3
18 | 1.0: the length of the interval, high end minus low end | a programmer thinking of array length might expect a count and get a real number or an error | 4
19 | 10: the measure of the interval in the mathematical sense, high end minus low end | an unfamiliar word for most programmers; could be read as 11, or as a verb that measures something else | 3
20 | 4: the number of values in the stepped range (0, 3, 6, 9) | reading it as the interval length 10, or dividing 10 by 3 and rounding the wrong way | 3
