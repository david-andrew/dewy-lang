"""Where a moved Dewy reader leaf's functions live in an isolated build that lacks the leaf."""

# (a leaf moved out of a Jo module without state of its own: an isolated build that has that module but
# not the leaf reads the leaf's functions from the module, a double or the real one)
LEAF_HOMES = {
    'lexer_scan': 'lex.jo',
    'frontend_symbols': 'dewy_fast.jo',
    'source_frontend': 'frontend.jo',
    'reader_initialize': 'dewy_context.jo',

    'dewy_frontend': 'dewy_fast.jo',
    'lexer_line_context': 'lex.jo',
    'lexer_helpers': 'lex.jo',
    'dewy_fast_lex': 'dewy_fast.jo',
    'dewy_fast_file': 'dewy_fast.jo',
    'dewy_direct_ops': 'dewy_direct.jo',
    'lexer_line_closes': 'lex.jo',
    'lexer_units': 'lex.jo',
    'lexer_errors': 'lex.jo',
    'dewy_node_ops': 'dewy_nodes.jo',
    'dewy_node_builds': 'dewy_nodes.jo',
    'dewy_node_rare': 'dewy_nodes.jo',
}
