"""compiler/bang_names.dewy: `!` is a name character, and the C habit `x!=y` (x bound, no `x!`)
warns in the editor too, suggesting `x not=? y`, or `x! = y` to keep the assignment (no warning)."""
from tests.test_core_editor_features import Client, compiler_path


def test_c_inequality_warns_in_the_editor(tmp_path):
    source = tmp_path / 'main.dewy'
    text = 'main = () => {\n    x = 3\n    y = 4\n    x!=y\n    z = 1\n    z! = y\n    printl(x! z!)\n}\n'
    source.write_text(text)
    client = Client(compiler_path(), tmp_path)
    try:
        published = client.set_text(source.as_uri(), text, 1)
        habit = [d for d in published if 'gives a new name' in d['message']]
        assert len(habit) == 1, published
        assert habit[0]['severity'] == 2 and habit[0]['range']['start']['line'] == 3, habit
        assert '`x not=? y`' in habit[0]['message'] and '`x! = y`' in habit[0]['message']
        assert not [d for d in published if d['severity'] == 1], published
    finally:
        client.close()
