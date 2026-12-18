# Three-way comparison and a last-index search, round 1

A Go/Rust port sweep (domain sweep 13) asked for two names: `compare(a b)` giving -1, 0 or 1 (Go's `cmp.Compare`, Rust's `Ord::cmp`), and `xs.last_index_of(x)` beside `xs.index_of(x)`.

## A. Three-way comparison

### What exists

- Ordering is `<?` and its derived operators, from `__lt__` on records. Arrays and tuples order element by element.
- `sorted`, `sort`, `min_by` and `max_by` take `key=` and `reverse=`; `sorted_with(less)` and `sort_with(less)` take a two-argument `less` for orders that need both values.
- David's operator list in resources/discussion_points.md has `__3way_compare__` for `a <=> b` ("could also be `__spaceship__`"). Nothing in LANGUAGE.md implements it.
- Python 3 removed `cmp` and `cmp=` for `key=`, for the same reasons.

### Is it needed beyond sorting?

Five programs, in [domainsweep13-r1/](domainsweep13-r1/), each written with today's forms and compiling and running. `#3` comments show the three-way form beside the lines it would replace.

| Program | Today's form | What three-way would change |
|---|---|---|
| a1_treemap: a tree map's insert and lookup | `if k <? n.key … else if n.key <? k … else …` | `match compare(k n.key)` with three arms: as long, one comparison instead of two (C++'s `std::map` also uses two `less`) |
| a2_search: Go's `BinarySearchFunc` | a `key=` function and `<?` (Python's `bisect` with `key=`) | nothing: the search needs only less-than and equality |
| a3_merge: k-way merge on a heap | `(value, run, position)` tuples, compared with `<?` | nothing: tuples already order value, then run |
| a4_versions: Go's `semver.Compare` | `version_key(v)` gives `[numbers release pre]`; versions sort with `key=` and compare with `<?` | the one function whose contract is the sign itself needs `if ka <? kb -1 else if kb <? ka 1 else 0` |
| a5_sortfunc: Go's `SortFunc` examples | tuple keys (`[e.dept -e.salary e.name]`), `reverse=`; a descending text key among others takes a `less` with an `if` per key | Go's `cmp.Or(cmp.Compare(…), …)` needs a chaining combinator too. Dewy's `or` on integers is bitwise, so `compare(…) or compare(…)` would be wrong when the first gives 1 and the second -1 |

Grades for today's forms (obvious, discoverable, concise, safe by default, complete; against Python, Go, Rust, TypeScript and Swift):

| Program | Obvious | Discoverable | Concise | Safe | Complete |
|---|---|---|---|---|---|
| a1 | 5 | 5 | 5 | 5 | 5 |
| a2 | 5 | 5 | 5 | 5 | 5 |
| a3 | 5 | 5 | 5 | 5 | 5 |
| a4 | 5 | 5 | 4 | 5 | 5 |
| a5 | 5 | 5 | 5 | 5 | 5 |

24 of 25. The 4 is a function whose API is the sign (a Go `Compare` port): one line, which Python 3 programs write the same way (`(a > b) - (a < b)`).
The sweep's need came from porting Go's pdqsort, whose functions take `cmp func(a, b E) int`; a Dewy sort takes `less`, and the port wrote two three-line helpers.
Taken without asking: a1's double comparison of the same pair of strings is a code-quality item for the compiler (one comparison can answer both tests), not a surface question.

### Cold read

The names were tested anyway, with three fresh readers, `a = 3` and `b = 7`, asked for the value and its kind. Caveat: the brief listed "a named outcome such as Less/Equal/Greater" as an example kind, which may have pulled readers toward it.

| Entry | Reader 1 | Reader 2 | Reader 3 | Verdict |
|---|---|---|---|---|
| `compare(a b)` | Less, a named outcome (5) | Less (3) | Less, or -1 (4) | pass |
| `a.compare(b)` | Less (5) | Less (3) | Less; unsure which side is the receiver (4) | pass |
| `a <=> b` | Less, or -1 elsewhere (4) | Less (3) | Less; may read as an iff test (4) | pass |
| `cmp(a b)` | Less, or -1 (4) | Less, or -1 (3) | Less, or -1 (4) | pass |
| `order(a b)` | unclear; maybe the sorted pair (2) | the sorted pair? (2) | reads as sorting (2) | fail |

No reader expected an integer first; all named Less/Equal/Greater, with -1 as a fallback.

### Recommendation

Drop it: no new name. Sorting, searching, merging and ordered maps grade 5 with `<?`, `key=`, tuples and `less`. The remaining case is a port of an API whose result is the sign, which is one line.
If David wants one anyway, his own `a <=> b` (`__3way_compare__`) read correctly. It should give a named outcome (`'less'|'equal'|'greater'`, a literal union as `kind=` uses) rather than -1/0/1: readers expected that, and an integer invites `or` chaining, which is bitwise in Dewy.

## B. Last index of a value

### What exists

- `xs.index_of(x)` gives the first position or `Missing`, and its result is known to be below `xs.length`.
- Text has `text.find(part)` and `text.rfind(part)`. D10 Q7 proposes renaming `rfind` to `find_last`, and D38 Q2 (prefer familiar words) uses `rfind` as an example.
- Arrays already have `xs.find(pred)` (an element) and `xs.find_index(pred)` in the library.

### Cold read

Same readers and round, `xs = [5 3 5 9]` and `x = 5`.

| Entry | Reader 1 | Reader 2 | Reader 3 | Verdict |
|---|---|---|---|---|
| `xs.last_index_of(x)` | 2 (5) | 2 (4) | 2 (5) | pass, best |
| `xs.index_of(x from_end=true)` | 2 (4) | 2 (4) | 2; maybe counted from the end (3) | pass |
| `xs.rindex_of(x)` | 2 (4) | 2 (3) | 2; maybe counted from the right (3) | pass |
| `xs.index_of_last(x)` | 2; could be the last element's index (3) | 2 (3) | 2 (4) | weak |
| `xs.last_index(x)` | 2; could be the final index, 3 (3) | 2 (4) | 2; without the argument, 3 (3) | weak |
| `xs.find_last(x)` | 2, or the element (2) | the element 5 (2) | 2, or the element (2) | fail: index or element |
| `xs.index_of(x)` (today) | 0 (5) | 0 (4) | 0 (5) | correct |

When nothing matches, readers expected none or -1. Dewy's `index_of` gives `Missing`, and so would this.

### Programs

Five programs in [domainsweep13-r1/](domainsweep13-r1/), marked as in [domainsweep11-r1.md](domainsweep11-r1.md) (`#P` lines use the proposal, and the `#T` lines after them are today's spelling). Today's form of each compiles and runs.

| Program | What it is | Today |
|---|---|---|
| b1_pathsplit | Go's `path.Split`, `Base` and `Ext` on bytes | an 8-line search from the end |
| b2_undo | undo back to the last checkpoint (Rust `rposition`) | the same helper |
| b3_dedupe | keep the last occurrence of each value | the same helper |
| b4_readings | the last outage and a level's first-to-last span | the same helper, plus a `first <=? last` guard |
| b5_stream_lines | complete lines up to the last newline of a read buffer | the same helper |

| Program | Obvious | Discoverable | Concise | Safe | Complete |
|---|---|---|---|---|---|
| b1 | 5 | 5 | 5 | 5 | 5 |
| b2 | 5 | 5 | 5 | 5 | 5 |
| b3 | 5 | 5 | 5 | 5 | 5 |
| b4 | 5 | 5 | 5 | 5 | 5 |
| b5 | 5 | 5 | 5 | 5 | 5 |

25 of 25, with the two bound facts below. It is the name in JavaScript, Java, Kotlin, C# and Swift (`lastIndex(of:)`); Go has `strings.LastIndex` but no slice form, Rust `iter().rposition`, and Python lists have no `rindex`.

### Recommendation

`xs.last_index_of(x)`: the last position of `x`, or `Missing`, beside `index_of`.
- It follows D38. Under Q1's snake_case it is `last_index_of`. Under Q2 (familiar words) it is the partner of `index_of` in every language that has `index_of`, whichever of `rfind` or `find_last` D10 Q7 picks for text.
- It should not copy text's name: `xs.find_last(x)` failed because `find` on arrays already gives an element.
- Taken without asking: the result is below `xs.length`, as `index_of`'s is, and when both searches of the same array for the same value succeed, `index_of <=? last_index_of`. b4 needed a guard for the second.
