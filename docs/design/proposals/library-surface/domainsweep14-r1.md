# Text case predicates: `is_upper` and `is_lower` (domainsweep14, round 1)

## Need

A sweep porting 15 small JavaScript and Swift libraries to Dewy (swift_algorithms among them)
needed a case test on text. Dewy has `is_alpha`, `is_digit`, `is_space` and `is_alnum`; Swift
has `isUppercase`, Python `isupper`, and JavaScript ports write `c === c.toUpperCase()`. The
port compared against `.lower` instead, which is true for text with no cased character
(`"1" =? "1".lower`), so a digit passed as lower case.

## Proposal

`text.is_upper` and `text.is_lower`, beside `is_alpha` and its family: true when the text has
at least one cased character and every cased character is upper (or lower) case, as Python's
`isupper` and `islower`. `"A1".is_upper` is true; `"123".is_upper` and `"".is_upper` are
false. Cased means Unicode's cased property, a grapheme at a time, as the family's classes are.

## Cold read (r63)

Three fresh readers (Sonnet, Haiku, Fable), no context, snippets shuffled per reader:
`name.is_lower`, `code.is_uppercase`, `word.is_upper`, `line.is_lowercase`. Asked: meaning,
results for "ABC" "Abc" "A1" "123" "" "ÉTÉ", safe or risky, confidence.

| Spelling | Read correctly | Confidence (a/b/c) |
|---|---|---|
| `is_upper` | 3/3 | 3/4/4 |
| `is_lower` | 3/3 (one took it as a likely alias of `is_lowercase`, shown beside it) | 3/2/4 |
| `is_uppercase` | 3/3 | 3/4/4 |
| `is_lowercase` | 3/3 | 3/4/4 |

All three called the members unable to fail. Their one surprise was text with no cased
character ("123", ""), false under Python's rule, which two of three gave. Two readers said
that having both spellings would make them wonder whether the two differ, so only one
spelling should exist.

## Recommendation

`is_upper` and `is_lower`: they read as well as the longer forms, match the family's short
words (`is_alpha`, `is_digit`) and the existing `.upper` and `.lower`, and are Python's names.
No alias for `is_uppercase`.

Not dogfooded: two predicates in an existing family, cold read only.
