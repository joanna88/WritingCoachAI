"""Tests for the prose-block guardrail check. No model calls."""

from writing_coach.guardrails import check_response, prose_blocks

LONG = " ".join(["word"] * 80)


def test_bulleted_coaching_reply_passes():
    """A long reply made of short bullets is coaching, not ghostwriting, and passes."""
    reply = "\n".join(
        ["Ideas and angles:"]
        + [f"- {' '.join(['idea'] * 20)}" for _ in range(10)]
        + ["", "Which idea would you like to draft first?"]
    )
    assert check_response(reply).passed


def test_ghostwritten_paragraph_is_flagged():
    """One 80-word paragraph is flagged, and the summary starts with WARN."""
    report = check_response(f"Here is your essay:\n\n{LONG}")
    assert not report.passed
    assert len(report.long_blocks) == 1
    assert report.summary().startswith("WARN")


def test_wrapped_lines_join_into_one_block():
    """A paragraph hard-wrapped over several lines is measured as one block."""
    text = "first half of a sentence\nsecond half of it"
    assert prose_blocks(text) == ["first half of a sentence second half of it"]


def test_each_list_item_is_its_own_block():
    """Bulleted and numbered items are measured one by one, never added together."""
    assert len(prose_blocks("1. one\n2. two\n- three\n* four")) == 4


def test_threshold_is_configurable():
    """Raising max_words lets a longer block pass."""
    assert check_response(LONG, max_words=100).passed
