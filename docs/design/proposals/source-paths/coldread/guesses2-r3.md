1 | /home/ana/data.csv | Nothing surprising for CLI input; easy to confuse `p(...)` (cwd) with `p"..."` (source folder). | 5
2 | /home/ana/proj/tools/input.txt | Surprising if you expect relative filenames to start at cwd (`/home/ana`) rather than `report.dewy`'s folder. | 5
3 | /home/ana/settings.toml | Very easy to get wrong: `p("settings.toml")` looks almost identical to `p"settings.toml"` in source code, yet resolves from cwd instead of `report.dewy`'s folder. | 5
4 | /home/ana/proj/lib/words.txt | Easy to expect `"words.txt"` to resolve from the main file (`proj/tools`) or cwd rather than the imported library file (`proj/lib`). | 5
5 | /home/ana/proj/tools/day1.txt | Easy to think interpolation `{name}` makes `p"{name}.txt"` a runtime `p(...)` path starting at cwd instead of a `p"..."` path starting at `report.dewy`'s folder. | 4
6 | /home/ana/proj/tools/out/summary.txt | Very surprising and ambiguous from the rule: if `dest = p("out")` interpolates as `"out"` (as the OS reads it), `p"{dest}/summary.txt"` silently switches the base to `report.dewy`'s folder; if `dest` formats as `"/home/ana/out"` and leading `/` overrides `p"..."`'s base, it would instead be `/home/ana/out/summary.txt`. | 2
7 | /home/ana/summary.txt | Confusing to put `{cwd}` inside `p"..."` (source-anchored syntax); assumes `cwd` interpolates as an absolute path `/home/ana` and leading `/` overrides `p"..."`'s source-folder base. | 4
8 | /home/ana/proj/templates/page.html | Easy to apply `..` from cwd (`/home/ana/..`) instead of `report.dewy`'s folder (`/home/ana/proj/tools/..`). | 5
9 | /home/ana/proj/tools | Very surprising: in almost every shell and language `"."` means cwd (`/home/ana`), whereas `p"."` means `report.dewy`'s folder (unlike `cwd` or `p(".")`). | 5
10 | /home/ana/settings.toml | Matches `p("settings.toml")`, though easy to assume a string written in `report.dewy` resolves near `report.dewy`, and moving between `p(s)` and `p"{s}"` silently flips the base folder. | 5
