# D48. Command-line arguments: text readers, subcommands and cross-argument rules: the whole design in programs

Moved from [open_decisions.md](../../open_decisions.md) to keep it short; the questions are there.

```dewy
# backup create docs photos -v      backup list      backup prune keep=5 -n      BACKUP_STORE=/mnt/b backup list
import argparse

Common:type = [
    store = argparse.Named<Path>(default=p"backups" env="BACKUP_STORE" help="where the backups live")
    verbose = argparse.Flag(help="name each file as it is copied")
]
CreateArgs:type = Common & [sources = argparse.Positional<array<Path>>(help="the folders to back up")]
ListArgs:type = Common & []
PruneArgs:type = Common & [
    keep = argparse.Named<int64<(>=? 1)>>(default=10 help="how many recent backups to keep")
    dry_run = argparse.Flag(short='n' help="name what would be removed, remove nothing")
]

# (copy_tree and remove_tree: the program's own helpers over walk, copy_to, unlink and rmdir)
needs_sources = (a:argparse.Parsed<CreateArgs>):>string | none =>
    if a.sources.is_empty "give at least one folder" else none
create = (a:argparse.Parsed<CreateArgs>) => {
    let target = p"{a.store}/{today}"
    target.make_dirs or_throw;
    loop source in a.sources {
        if a.verbose printl"copying {source}"
        copy_tree(source p"{target}/{source.name}");
    }
}
backups = (store:Path):>array<Path> => [loop name in (store.list ?? []).sorted p"{store}/{name}"]
list_backups = (a:argparse.Parsed<ListArgs>) => loop b in backups(a.store) printl(b.name)
prune = (a:argparse.Parsed<PruneArgs>) => {
    let all = backups(a.store)
    loop old in all[$clamp ..all.length - a.keep) {
        printl(if a.dry_run "would remove {old.name}" else "removing {old.name}")
        if not a.dry_run remove_tree(old);
    }
}

main = (argv:array<string>) => argparse.dispatch(argv about="keep dated copies of folders" version="1.0.0" [
    create = argparse.Subcommand(CreateArgs @create check=@needs_sources help="copy folders into a new backup")
    list = argparse.Subcommand(ListArgs @list_backups help="show the backups, oldest first")
    prune = argparse.Subcommand(PruneArgs @prune help="remove all but the newest backups")
])
```
