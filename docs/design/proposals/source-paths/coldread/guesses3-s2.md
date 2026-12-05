1 | /home/ana/proj/tools/data.csv | argv[1] uses source file folder, not cwd | 5
2 | /home/ana/proj/tools/input.txt | p"..." starts at source file folder, not cwd | 5
3 | /home/ana/proj/tools/settings.toml | computed path p(text) behaves like p"..." | 5
4 | /home/ana/proj/lib/words.txt | function in another file uses that file's folder, not caller's | 5
5 | /home/ana/proj/tools/day1.txt | string interpolation is treated as computed path from source folder | 5
6 | /home/ana/proj/tools/out/summary.txt | dest is absolute path, so interpolation forms absolute path | 4
7 | /home/ana/summary.txt | cwd explicitly uses working directory, bypassing source folder | 5
8 | /home/ana/proj/templates/page.html | relative path uses .. to navigate outside source folder | 5
9 | /home/ana/proj/tools | p"." points to source file directory, not cwd | 5
10 | /home/ana/proj/tools/settings.toml | variable string in p(s) uses source file folder | 5
