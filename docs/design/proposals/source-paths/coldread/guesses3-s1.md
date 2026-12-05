1 | /home/ana/proj/tools/data.csv | Using p(...) on a CLI argument resolves relative to report.dewy's folder rather than cwd; Path(argv[1]) is likely what was intended | 5
2 | /home/ana/proj/tools/input.txt | Resolves relative to report.dewy's folder rather than cwd | 5
3 | /home/ana/proj/tools/settings.toml | Call form p("...") behaves identically to p"..." and resolves relative to the source file's folder rather than cwd | 5
4 | /home/ana/proj/lib/words.txt | Resolves relative to words.dewy where p"words.txt" is written, not the caller report.dewy or cwd | 5
5 | /home/ana/proj/tools/day1.txt | Interpolated p"..." still anchors at report.dewy's folder rather than cwd | 5
6 | /home/ana/proj/tools/out/summary.txt | p(argv[2]) anchors user-supplied "out" at report.dewy's folder instead of cwd, and interpolating dest back into p"..." relies on dest stringifying as an absolute path | 4
7 | /home/ana/summary.txt | Since cwd is an absolute path, interpolating it into p"..." overrides source-file anchoring and targets cwd; easy to mix up with relative p"..." | 5
8 | /home/ana/proj/templates/page.html | Parent segment .. resolves relative to report.dewy's folder (/home/ana/proj/tools) rather than cwd | 5
9 | /home/ana/proj/tools | p"." refers to the source file's directory rather than the working directory cwd, which is easy to misread | 5
10 | /home/ana/proj/tools/settings.toml | Passing a variable to p(s) still anchors at the folder where p is written, not cwd or where s was defined | 5
