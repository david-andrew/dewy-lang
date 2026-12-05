# Today-variants, run by the coordinator (master 6be2b72d0, this desktop)

Written on paper by the dogfooder (no compiler access); many failures are the writer's mistakes, not
findings. Findings are marked.

| File | Result |
|---|---|
| 01 | slice `windows[1..]` unproven (writer: no nonempty guard) |
| 02 | runs: `part 1: 24000`, `part 2: 45000` |
| 03 | writer: no `.codepoint` member |
| 04 | writer: bare literal arms are decided but not landed (`<"port"> =>` today) |
| 05 | needs an `input` file (reads from the cwd) |
| 06 | writer: `if c 1` filter form |
| 07 | runs: `oslo mean -2.25`, `spread 20.0` |
| 08 | writer: no `pad_right` |
| 09 | writer: `main:>void \| ValidationError` with a one-off `error"..."` |
| 10 | runs |
| 11 | **finding:** `loop t in atlas { $runtime_assert t.pixels.length =? 256 }` does not prove `t.pixels[y*16 + x]` in a later comprehension: the per-element fact covers an element's own length, not a field of a record element. The all() fact must reach record fields (report issue 9). |
| 12 | writer: `xs.count(f)` mix-up |
| 13 | **finding-ish:** `walls[r w-1]` needs `w >? 0`: border checks need a nonempty fact |
| 14 | runs: `present: 1, valid: 1` (today via `.get`) |
