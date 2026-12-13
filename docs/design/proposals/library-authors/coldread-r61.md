# Cold read: a name for the ordering constraint (D81 Q1)

Three readers with no context saw `<K of NAME>` for five names, shuffled, and said what K must support, whether `string`, a record with no ordering and `float64` are accepted, and their confidence (1–5).

Brief: "A generic function declares a type parameter K with a constraint written `<K of NAME>`. Say what the constraint requires of K; whether `string`, a record type with no ordering defined, and `float64` would be accepted; your confidence, 1–5."

| Name | Reader 1 | Reader 2 | Reader 3 | Reading |
|---|---|---|---|---|
| `Ordered` | 3 | 3 | 4 | All three: has `<?` and friends; string yes, unordered record no, `float64` yes (one cited Go's `cmp.Ordered`). Correct. |
| `TotallyOrdered` | 3 | 4 | 5 | Read as a total order, so all three expected `float64` to be rejected for NaN. Wrong for Dewy, which sorts floats by IEEE totalOrder. |
| `Sortable` | 2 | 3 | 3 | Ordering for sorting; one reader wondered if K was a collection. |
| `Orderable` | 2 | 2 | 3 | A fuzzier synonym of `Ordered`. |
| `Comparable` | 2 | 2 | 2 | Split between equality only (Go's `comparable`) and ordering (Java's). Dropped. |

Kept: `Ordered`.

Source: the library-author sweep (2026-12-13), in which a key type with no order failed deep inside a sorted-map library. The question is D81 Q1 in [open_decisions.md](../../open_decisions.md).
