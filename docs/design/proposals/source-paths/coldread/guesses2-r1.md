1 | /home/ana/data.csv | Easy to confuse whether argv paths resolve from cwd or the script folder, though p(...) makes it cwd | 5
2 | /home/ana/proj/tools/input.txt | Easy to assume a bare path literal starts at cwd (/home/ana/input.txt) rather than the source file's folder | 5
3 | /home/ana/settings.toml | p("...") and p"..." look nearly identical yet resolve from completely different bases (cwd vs source file folder) | 5
4 | /home/ana/proj/lib/words.txt | Caller in report.dewy might expect words.txt to resolve from report.dewy's folder or cwd rather than words.dewy's folder; also raises questions if compiled binaries move from source paths | 4
5 | /home/ana/proj/tools/day1.txt | Mixing runtime interpolation {name} inside p"..." blurs static vs dynamic paths and might trick someone into thinking it starts at cwd | 4
6 | /home/ana/out/summary.txt | Big trap: if p(argv[2]) stringifies as relative "out" rather than absolute "/home/ana/out", then p"{dest}/summary.txt" becomes p"out/summary.txt" and silently resolves from report.dewy's folder (/home/ana/proj/tools/out/summary.txt) instead of cwd | 2
7 | /home/ana/summary.txt | Using source-relative p"..." to build a cwd-relative path feels backwards and relies on {cwd} stringifying as an absolute path | 4
8 | /home/ana/proj/templates/page.html | Only surprising if you forget p"..." starts at the source file's folder rather than cwd | 5
9 | /home/ana/proj/tools | Very surprising: p"." refers to the source file's folder, whereas "." almost universally means cwd; also unclear if printl prints trailing "/." | 4
10 | /home/ana/settings.toml | Extracting a string from p"settings.toml" into let s = "settings.toml" and calling p(s) silently switches the base from source folder to cwd | 5
