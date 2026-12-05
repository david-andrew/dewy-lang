1 | /home/ana/data.csv | Nothing surprising; matches CLI intuition, though you must distinguish Path() from p"..." | 5
2 | /home/ana/proj/tools/input.txt | Easy to expect cwd (/home/ana/input.txt) as in most languages; also ties compiled binary to source tree location | 5
3 | /home/ana/settings.toml | Easy to confuse Path("...") with p"..." when passing a hardcoded string literal and get source dir vs cwd backwards | 5
4 | /home/ana/proj/lib/words.txt | Might mistakenly expect caller's dir (/home/ana/proj/tools) or cwd (/home/ana) instead of the defining library file's dir | 5
5 | /home/ana/proj/tools/day1.txt | Whether the interpolated prefix is a String vs a Path changes the root (source dir vs that path), which is subtle; might also assume cwd | 4
6 | /home/ana/out/summary.txt | Clear because dest is a Path, though forgetting Path() on argv[2] (leaving it a String) would silently switch to source dir | 5
7 | /home/ana/summary.txt | Very clear; only potential gotcha is remembering cwd is a Path (so it overrides source dir at start of p"...") rather than a String | 5
8 | /home/ana/proj/templates/page.html | Easy to accidentally resolve .. from cwd (/home/templates/page.html); also bakes compile-time source layout into compiled binary | 5
9 | /home/ana/proj/tools | Very easy to misread p"." as cwd (/home/ana) instead of the source file's folder; also unclear if trailing "/." stays when printed | 4
10 | /home/ana/settings.toml | Consistent with Path("settings.toml"), though easy to confuse Path(s) (cwd) with p"{s}" (source dir when s is a String) | 5
