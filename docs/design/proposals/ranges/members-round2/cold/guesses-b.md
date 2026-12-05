1 | 10: the integers 0 through 9, the count of values in the half-open range | Expecting 11 by counting both ends, or thinking the end is included | 4
2 | 9: the integers 1 through 9, since both ends are excluded | Forgetting that 0 is excluded and counting 10 | 3
3 | 10: the interval length from 0 to 10, the distance between the ends | Reading span as the integer count (11) or as an unfamiliar member | 2
4 | 11: the integers 0 through 10 inclusive, the number of values | Assuming size is the real-number measure (10) rather than the element count | 3
5 | 11: the integers 0 through 10 inclusive, the number of values | Assuming count excludes the closed end, giving 10 | 4
6 | Runs the body n times, once for each of n-1 down to 0, in reverse order | Off-by-one on n, or expecting reversed to run an empty loop when n is 0 | 4
7 | 10: the real length of the interval from 0 to 10 | Expecting the integer count 11 because the ends are included | 2
8 | The values 9, 8, ..., 0 in reverse order, 10 values; the end 10 stays excluded | Thinking reversed makes the range include 10, or that it goes from 10 down | 3
9 | 1.0: the real width of the interval, unaffected by the open end at 0.0 | Expecting 0.0 or a count, or assuming an open end shrinks the width | 4
10 | 10: the real length of the open interval from 0 to 10 | Expecting the integer count 9 because both ends are excluded | 3
11 | 10: the real width of the open interval from 0 to 10 | Expecting 9 as the integer count of values between the excluded ends | 3
12 | 3: the positions 2, 3 and 4 selected from xs, the count of elements taken | Expecting 4 or 5 by including the end 5 | 4
13 | 10: the real width of the closed interval from 0 to 10 | Expecting 11 as the integer count, because the closed end is included | 3
14 | The time elapsed from start to finish, a duration with no count of values | Assuming a count of ticks or an integer, when it is a duration with units | 2
15 | 9: the integers 1 through 9 if size counts values in an open range | Expecting 10 or 11, or assuming size is measure rather than count | 2
16 | 10: the integers 0 through 9, or the real length 10 | Expecting 11 by including the excluded end, or confusing count with length | 3
17 | 10: the interval length from 0 to 10, the distance between the ends | Reading span as an integer count of values (9) for an open range | 2
18 | 1.0: the real length of the interval from 0.0 to 1.0, open at the left | Expecting 0.0 or an integer count since the open end is excluded | 3
19 | 10: the measure of the closed interval from 0 to 10, a real length | Expecting the integer count 11, or an unfamiliar member with no clear meaning | 2
20 | 4: the stepped values 0, 3, 6, 9, the count of elements in the stepped range | Expecting 10, the span from 0 to the excluded end, or a step of 10 instead of 3 | 2
