PART 1
1 | stacks rows into a fixed-size 2D array | C = it returns a failure value for the caller to handle | 3
2 | casts or converts rows to an array of size [n n] | B = it crashes/panics at run time | 3
3 | stacks rows into a 2D array, propagating failure via or_throw | C = it returns a failure value for the caller to handle | 4
4 | stacks rows with an explicit error option on mismatch | C = it returns a failure value for the caller to handle | 3
5 | casts rows to an array type of length [n n] | A = the program does not compile unless the compiler can prove the lengths | 4
6 | stacks rows into a 2D array | C = it returns a failure value for the caller to handle | 3
7 | stacks rows into a 2D array or union with ShapeMismatch failure | C = it returns a failure value for the caller to handle | 4
8 | casts/converts rows to array with size [n n] and propagates failure | C = it returns a failure value for the caller to handle | 4
9 | assigns rows to a fixed-size array type | A = the program does not compile unless the compiler can prove the lengths | 4
10 | strictly stacks rows into a 2D array | C = it returns a failure value for the caller to handle | 3

PART 2
1 | (i) one row longer or shorter than the others | 3
2 | (i) one row longer or shorter than the others | 4
3 | (i) one row longer or shorter than the others | 4
4 | (i) one row longer or shorter than the others | 3
5 | (i) one row longer or shorter than the others | 3
6 | (i) one row longer or shorter than the others | 4

PART 3
1 | element-by-element equality check between characters of "#..#" and "#", printing the boolean array | yes | n/a | 4
2 | finds the maximum word length from words | yes | n/a | 4
3 | checks whether all lines have length equal to size | no | no | 4
4 | element-by-element equality comparison of names with "bob" | yes | n/a | 4
5 | finds the first prime number greater than 1000 from the range 1.. | no | no | 4
6 | checks whether all lines have length equal to size | no | no | 3
7 | casts the string "#..#" to an array of characters | yes | n/a | 4
8 | checks whether all lines have length equal to size (using a comprehension array) | yes | no | 4
9 | computes the sum of the total field across all orders | yes | n/a | 4
10 | element-by-element equality check between characters of "#..#" and "#", printing the boolean array | yes | n/a | 4
11 | joins upper-cased words with a space | yes | n/a | 4
12 | prints each line and checks whether all lines have length equal to size | no | no | 4
