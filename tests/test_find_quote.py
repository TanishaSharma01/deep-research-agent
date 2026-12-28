from deep_research_agent.nodes import find_quote

TEXT = "Intro. About **46%** of\nleaders saw no change. The end."


def test_finds_a_quote_despite_markdown_and_spacing():
    assert find_quote("about 46% of leaders", TEXT) == TEXT


def test_rejects_a_changed_number_or_partial_word():
    assert find_quote("about 47% of leaders", TEXT) is None
    assert find_quote("6% of leaders", TEXT) is None
    assert find_quote("", TEXT) is None


def test_keeps_only_nearby_text():
    far = "x " * 2000
    context = find_quote("no change", f"{far}saw no change here {far}")
    assert "saw no change here" in context and len(context) < 1300
