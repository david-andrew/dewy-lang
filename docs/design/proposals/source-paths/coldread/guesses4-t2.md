1 | /home/ana/data.csv | Path(argv[1]) uses cwd (/home/ana), not source file dir | 5
2 | /home/ana/proj/tools/input.txt | p"..." starts at source file folder (/home/ana/proj/tools) | 5
3 | /home/ana/settings.toml | Path("settings.toml") uses cwd (/home/ana) | 5
4 | /home/ana/proj/lib/words.txt | p"words.txt" in words.dewy starts at words.dewy's folder (/home/ana/proj/lib) | 5
5 | /home/ana/proj/tools/day1.txt | p"{name}.txt" starts at source file folder, interpolates name | 5
6 | /home/ana/out/summary.txt | dest is Path(argv[2]) relative to cwd (/home/ana/out), p"{dest}/summary.txt" continues from dest | 5
7 | /home/ana/summary.txt | cwd is working directory (/home/ana) | 5
8 | /home/ana/proj/templates/page.html | .. goes up from /home/ana/proj/tools to /home/ana/proj, then templates/page.html | 5
9 | /home/ana/proj/tools | p"." refers to source file folder (/home/ana/proj/tools) | 5
10 | /home/ana/settings.toml | Path(s) uses cwd (/home/ana) regardless of variable source | 5
