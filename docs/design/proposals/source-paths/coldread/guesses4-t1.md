1 | /home/ana/data.csv | Nothing surprising; Path(text) resolves relative to cwd as expected for CLI arguments | 5
2 | /home/ana/proj/tools/input.txt | Easy to assume a bare relative path literal resolves relative to cwd rather than the source file's folder | 5
3 | /home/ana/settings.toml | Easy to confuse Path("...") (cwd-relative) with p"..." (source-file-relative), especially with a string literal | 5
4 | /home/ana/proj/lib/words.txt | Callers may mistakenly expect p"words.txt" inside an imported library to resolve relative to main's folder or cwd instead of words.dewy's folder | 5
5 | /home/ana/proj/tools/day1.txt | Easy to confuse with path interpolation: since `name` is a String rather than a Path, it still starts at the source file's folder rather than cwd | 4
6 | /home/ana/out/summary.txt | Because `dest` is a Path, interpolating it first overrides the source-file base; readers must know `dest`'s type to tell whether line 5 or line 6 behavior applies | 5
7 | /home/ana/summary.txt | Relies on knowing `cwd` has type Path (not String) so `p"{cwd}/..."` continues from `cwd` instead of `report.dewy`'s folder | 5
8 | /home/ana/proj/templates/page.html | Intuitive for project-relative paths, though forgetting p"..." is source-file-relative would resolve `..` relative to cwd instead | 5
9 | /home/ana/proj/tools | Very easy to assume `p"."` means cwd (/home/ana) rather than the directory containing `report.dewy` | 5
10 | /home/ana/settings.toml | Easy to mix up `Path(s)` (cwd-relative) with `p"{s}"` (source-file-relative when `s` is a String) | 5
