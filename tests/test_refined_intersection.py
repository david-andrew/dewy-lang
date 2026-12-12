"""`A & B` of refined types (type_member_checks type_meet_refined) is the type with both
contracts, int and rational alike; type_format shows it as written. `A & B` in a type
declaration of built-in refined types is that type, not a record (dewy_reader
rd_dc_intersection_next)."""
from tests.test_core_editor_features import Client, at, compiler_path, hover_text


def test_intersection_of_refined_types_shows_as_written(tmp_path):
    source = ('Fraction:type = rational<(>=? 0)> & rational<(<? 1)>\n'
              'f = (x:int<(>=? 0)> & int<(<? 100000)>):>int => x\n'
              'g = (q:Fraction):>rational => q\n'
              'main = () => {\n'
              '    printl(f(3))\n'
              '    printl(g(1/2))\n'
              '}\n')
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(path.as_uri(), source, 1)
        assert not [d for d in diagnostics if d['severity'] == 1], diagnostics
        shown = hover_text(client, at(path, source, 'f(3)'))
        assert 'int<(>=? 0)> & int<(<? 100000)>' in shown, shown
        shown = hover_text(client, at(path, source, 'g(1/2)'))
        assert 'rational<(>=? 0)> & rational<(<? 1)>' in shown or 'Fraction' in shown, shown
    finally:
        client.close()
