"""Where a moved editor (IDE, LSP, formatter) leaf's functions live in an isolated build that lacks the leaf."""

# (a leaf moved out of a Jo module without state of its own: an isolated build that has that module but
# not the leaf reads the leaf's functions from the module, a double or the real one)
LEAF_HOMES = {
    'formatter_cli': 'fmt.jo',
    'ide_output': 'ide.jo',
    'ide_ops': 'ide.jo',
    'ide_index': 'ide.jo',
    'ide_text': 'ide.jo',
    'fmt_ops': 'fmt.jo',
    'ide_decls': 'ide.jo',
}
