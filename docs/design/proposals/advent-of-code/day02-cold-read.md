# Cold read 44: types from values, character-typed strings (three fresh readers a, b, c)

Context given: `order = 'roygbv'`, `ranks = ['gold'->1 'silver'->2 'bronze'->3]`. Question: which values belong to the declared type, and what happens to a value that doesn't.

| Spelling | Read correctly | Confidence (a/b/c) | Verdict |
|---|---|---|---|
| `union_of(order)` | 3/3: the six characters | 3/3/3 | pass |
| `union_of(ranks.keys)` | 3/3 | 4/3/3 | pass |
| `literal_union(order)` | 2/3: one reader took it as the single value `'roygbv'` | 3/4/3 | fail on strings |
| `literal_union(ranks.keys)` | 3/3 | 4/4/4 | pass |
| `set(order) as type` | 3/3 | 2/3/4 | pass, lowest confidence |
| `string<Waypoint>` | 3/3: every character a Waypoint, empty included | 2/3/3 | pass |
| `string<chars=Waypoint>` | 3/3 | 3/3/4 | pass, highest confidence |
| `string<alphabet=Waypoint>` | 3/3 | 3/3/3 | pass |

Rejection: all readers expected an error, at compile time for known values and at run time otherwise.
