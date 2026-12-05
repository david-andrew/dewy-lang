import re,subprocess,collections,sys
files=subprocess.run(['git','ls-files','*.dewy'],capture_output=True,text=True).stdout.split()
# endpoint kinds that are not integers
dec=r'-?\d+\.\d+'
lit=r'(?:instant|utc|date|zoned|time|t)"[^"]*"'
quote=r"'[^']*'|\"[^\"]*\""
pat=re.compile(r'(?:(%s)|(%s)|(%s))\s*\.\.|\.\.\s*(?:(%s)|(%s)|(%s))'%(dec,lit,quote,dec,lit,quote))
hits=collections.defaultdict(list)
for f in files:
    if f.startswith('docs/design/proposals'): continue
    try: src=open(f,encoding='utf-8').read()
    except: continue
    for n,line in enumerate(src.split('\n'),1):
        code=line.split('#')[0]
        for m in pat.finditer(code):
            g=m.groups()
            kind='decimal' if (g[0] or g[3]) else 'time/date literal' if (g[1] or g[4]) else 'quoted'
            hits[kind].append(f"{f}:{n}: {line.strip()[:110]}")
            break
for k,v in hits.items():
    print(f"== {k}: {len(v)} lines, {len(set(x.split(':')[0] for x in v))} files")
    for x in v[:int(sys.argv[1]) if len(sys.argv)>1 else 15]: print('  ',x)
