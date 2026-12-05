1 | /home/ana/data.csv | argv[1] is relative to CWD (/home/ana), not source file | 5
2 | /home/ana/proj/tools/input.txt | p"..." starts at the source file folder (/home/ana/proj/tools) | 5
3 | /home/ana/settings.toml | p(...) with string literal evaluates at runtime, starting at CWD (/home/ana) | 5
4 | /home/ana/proj/lib/words.txt | p"..." in words.dewy starts at words.dewy's folder (/home/ana/proj/lib) | 5
5 | /home/ana/proj/tools/day1.txt | String interpolation in path literal p"..." inherits source file base directory | 5
6 | /home/ana/proj/tools/out/summary.txt | dest created via p(argv[2]) starts at CWD (/home/ana), then p"..." interpolation uses source file base or combines with dest? Wait, p"{dest}/summary.txt" is a path literal p"..." starting at source file folder (/home/ana/proj/tools), but interpolates absolute path dest (/home/ana/out), so it evaluates to /home/ana/out/summary.txt | 4
7 | /home/ana/summary.txt | cwd is the working directory (/home/ana), so p"{cwd}/summary.txt" resolves to /home/ana/summary.txt | 5
8 | /home/ana/proj/templates/page.html | p"../templates/page.html" resolves relative to source file folder (/home/ana/proj/tools -> /home/ana/proj/templates) | 5
9 | /home/ana/proj/tools | p"." resolves to the source file's folder (/home/ana/proj/tools) | 5
10 | /home/ana/settings.toml | p(s) uses runtime CWD (/home/ana) even though s is a local variable | 5
