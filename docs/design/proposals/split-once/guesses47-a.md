split_first | returns a group (first, rest) = ("a", "b,c"), the text before the first separator and everything after it | returns an error the caller must handle, since there is no first piece to split off | confidence 3
split2 | returns a group of two pieces ("a", "b,c"), splitting at the first separator only | returns an error, since the text does not split into two parts | confidence 2
split_pair | returns a group (left, right) = ("a", "b,c"), splitting at the first separator into a pair | returns an error, since there is no pair to return | confidence 3
cut | returns a group (before, after, found) = ("a", "b,c", true), splitting at the first separator | returns ("a,b,c", "", false), the whole text as before, an empty after, and found set to false | confidence 4
split_once | returns a group (before, after) = ("a", "b,c"), splitting only at the first occurrence of the separator | returns an error, since there is nothing to split on | confidence 3
split_at_first | returns a group (before, after) = ("a", "b,c"), splitting at the first occurrence of the separator | returns an error, since the separator is missing | confidence 3
partition | returns a group (before, separator, after) = ("a", ",", "b,c"), keeping the separator as the middle value | returns ("a,b,c", "", ""), the whole text as before and empty separator and after | confidence 4
