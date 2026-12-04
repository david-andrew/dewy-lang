#!/usr/bin/env python3
"""Rough inventory of shape-taking constructor calls in the repo (.dewy files)."""
import re, subprocess, sys, collections, os

REPO = os.path.expanduser("~/dev/dewy-lang")
NAMES = ["fill", "zeros", "ones", "rand", "randn", "reshape", "eye"]
files = subprocess.run(["git", "ls-files", "*.dewy", "*.md"], cwd=REPO, capture_output=True, text=True).stdout.split()
OPS = set("+ - * / // % ^ and or =? <? >? <=? >=? not=? .. ..< , ;".split())
pat = re.compile(r"(?<![\w.$])(" + "|".join(NAMES) + r")(<[^<>()]*>)?\(")

def split_args(s, i):
    """s[i] is just after '('. Return (args, end)."""
    depth = 0; cur = ""; args = []; j = i; instr = None
    while j < len(s):
        ch = s[j]
        if instr:
            cur += ch
            if ch == instr: instr = None
            j += 1; continue
        if ch in "\"'":
            instr = ch; cur += ch; j += 1; continue
        if ch in "([{":
            depth += 1; cur += ch
        elif ch in ")]}":
            if depth == 0:
                if cur.strip(): args.append(cur.strip())
                return args, j
            depth -= 1; cur += ch
        elif ch in " \t" and depth == 0:
            if cur.strip(): args.append(cur.strip()); cur = ""
        elif ch == "\n" and depth == 0:
            return None, j
        else:
            cur += ch
        j += 1
    return None, j

def join_ops(toks):
    out = []
    for t in toks:
        if out and (t in OPS or out[-1] in OPS or out[-1].endswith(tuple("+-*/^%")) and not out[-1].startswith("-") and len(out[-1])>1 and out[-1][-1] in "+*/^%"):
            out[-1] = out[-1] + " " + t
        elif t.startswith("=") and out:
            out[-1] += " " + t
        else:
            out.append(t)
    return out

stats = collections.Counter()
where = collections.defaultdict(collections.Counter)
examples = collections.defaultdict(list)
for f in files:
    if f.startswith("resources/") or f.startswith("site/"):
        continue
    try:
        text = open(os.path.join(REPO, f), encoding="utf-8").read()
    except Exception:
        continue
    for m in pat.finditer(text):
        name = m.group(1); targs = m.group(2)
        args, end = split_args(text, m.end())
        if args is None:
            continue
        args = join_ops(args)
        named = [a for a in args if re.match(r"^\w+=", a) and not a.startswith("==")]
        pos = [a for a in args if a not in named]
        if name == "fill":
            shape_args = len(pos) - 1
        elif name == "reshape":
            shape_args = len(pos) - 1
        else:
            shape_args = len(pos)
        shape_kind = "array" if shape_args == 1 and pos[-1].startswith("[") and name in ("reshape",) else str(shape_args)
        key = (name, "T" if targs else "", shape_kind)
        stats[key] += 1
        top = f.split("/")[0] if "/" in f else f
        if f.startswith("tests/"):
            top = "/".join(f.split("/")[:2])
        where[key][top] += 1
        if len(examples[key]) < 3:
            examples[key].append(f"{f}: {text[m.start():end+1][:80]}")

for key in sorted(stats):
    print(f"{key[0]:8} {key[1]:2} dims={key[2]:6} {stats[key]:5}  {dict(where[key])}")
    for e in examples[key]:
        print("      ", e)
