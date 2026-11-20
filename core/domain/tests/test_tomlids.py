"""tomlids: the ids a file cites are translated in its text, the rest of it is left byte for byte."""

from debussy.kernel.tomlids import Place, retranslate

AGENTS = {"ravel": "k7m2qx", "satie": "p3d9ra"}
BOARDS = {"livraison": "b4n8vz"}


def post(text: str) -> str:
    return retranslate(text, [Place("[board]", "master", "post", AGENTS)])


def test_an_agent_is_translated_whatever_the_form_of_its_post():
    assert post('[board]\nmaster = "ravel"\n') == '[board]\nmaster = "k7m2qx"\n'
    assert post('[board]\nmaster = ["ravel", "satie", "other"]\n') == '[board]\nmaster = ["k7m2qx", "p3d9ra", "other"]\n'
    assert post("[board]\nmaster = { ravel = 2, satie = 1 }\n") == "[board]\nmaster = { k7m2qx = 2, p3d9ra = 1 }\n"
    assert post('[board]\nmaster = { "ravel" = 2 }\n') == '[board]\nmaster = { "k7m2qx" = 2 }\n'


def test_the_long_form_translates_its_agents_and_leaves_its_words_and_its_brief():
    text = '[board]\nmaster = { agents = { ravel = 2 }, threshold = 60, brief = "ravel demande ravel" }\n'
    assert post(text) == '[board]\nmaster = { agents = { k7m2qx = 2 }, threshold = 60, brief = "ravel demande ravel" }\n'
    assert post('[board]\nmaster = { agents = ["ravel"], brief = "x" }\n') == '[board]\nmaster = { agents = ["k7m2qx"], brief = "x" }\n'


def test_a_comment_and_a_free_text_stay_as_they_were():
    text = '# ravel garde ce board\n[board]\nname = "ravel"  # ravel\nmaster = "ravel"  # ravel, encore\nbrief = "ravel"\n'
    assert post(text) == text.replace('master = "ravel"', 'master = "k7m2qx"')


def test_a_post_over_several_lines_is_read_whole():
    text = '[board]\nmaster = [\n  "ravel",  # le premier\n  "satie",\n]\nafter = "ravel"\n'
    assert post(text) == text.replace('"ravel",', '"k7m2qx",', 1).replace('"satie"', '"p3d9ra"')


def test_only_the_table_and_the_key_named_are_read():
    text = '[board]\nname = "ravel"\n[[states]]\nmaster = "ravel"\n'
    assert post(text) == text
    states = retranslate(text, [Place("[[states]]", "master", "post", AGENTS)])
    assert states == text.replace('master = "ravel"', 'master = "k7m2qx"')


def test_a_prefix_reads_what_follows_it():
    place = Place("[board]", "for", "word", BOARDS, prefix="master:")
    assert retranslate('[board]\nfor = "master:livraison"\n', [place]) == '[board]\nfor = "master:b4n8vz"\n'
    assert retranslate('[board]\nfor = "instance"\n', [place]) == '[board]\nfor = "instance"\n'


def test_a_list_of_words_is_translated_and_a_text_that_does_not_read_is_left():
    place = Place("[[groups]]", "boards", "word", BOARDS)
    assert retranslate('[[groups]]\nboards = ["livraison", "x"]\n', [place]) == '[[groups]]\nboards = ["b4n8vz", "x"]\n'
    broken = '[board]\nmaster = [ "ravel"\n'
    assert post(broken) == broken


def test_translating_twice_changes_nothing_more():
    once = post("[board]\nmaster = { ravel = 2 }\n")
    assert post(once) == once
