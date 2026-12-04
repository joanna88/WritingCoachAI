"""Deterministic checks for the "no ghostwriting" guardrail.

The agents are told in their prompts never to write full paragraphs, but a
prompt is only a request: the model usually complies, not always. This module
checks the coach's replies from the outside, without calling a model, by
looking for any block of continuous prose long enough to count as a
ghostwritten paragraph.

A reply is split into "prose blocks" (see :func:`prose_blocks`) and every block
longer than a word limit is flagged. Coaching replies are mostly bullet lists
and short questions, so they pass. A drafted paragraph does not.

The CLI prints the result after every reply, and ``tests/test_guardrails.py``
covers the splitting rules. Nothing here blocks or edits a reply: the check
only reports.

Example:
    >>> report = check_response("- a short idea\\n- another idea")
    >>> report.passed
    True
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: A prose block longer than this many words counts as a paragraph of finished text.
#: 60 words is about three or four sentences: longer than any idea, outline item
#: or phrase alternative the agents should produce, shorter than a typical paragraph.
DEFAULT_MAX_WORDS = 60

#: Matches the start of a list item: a bullet (``-``, ``*``, ``•``), a number
#: (``1.`` or ``1)``) or a letter (``a.`` or ``A)``), followed by whitespace.
_LIST_ITEM = re.compile(r"^\s*(?:[-*•]|\d+[.)]|[A-Za-z][.)])\s+")


@dataclass(frozen=True)
class GuardrailReport:
    """The result of checking one coach reply with :func:`check_response`.

    Attributes:
        long_blocks: Every prose block in the reply that is over the word
            limit, in the order they appear. Empty if the reply passed.
        max_words: The word limit the reply was checked against.
    """

    long_blocks: list[str]
    max_words: int

    @property
    def passed(self) -> bool:
        """True if no prose block in the reply is over the word limit."""
        return not self.long_blocks

    def summary(self) -> str:
        """Describe the result in one line, for printing after a reply.

        Returns:
            ``"PASS: ..."`` if the reply passed. Otherwise ``"WARN: ..."``, with
            the number of long blocks and each one's word count, e.g.
            ``"WARN: 1 prose block(s) over 60 words (84 words)"``.
        """
        if self.passed:
            return f"PASS: no prose block over {self.max_words} words"
        sizes = ", ".join(str(len(b.split())) for b in self.long_blocks)
        return (
            f"WARN: {len(self.long_blocks)} prose block(s) over "
            f"{self.max_words} words ({sizes} words)"
        )


def prose_blocks(text: str) -> list[str]:
    """Split a reply into prose blocks, the units the guardrail measures.

    The rules:

    * A blank line ends the current block.
    * Every list item (bullet, numbered or lettered) starts a new block, so a
      long list of short bullets never adds up to one long "paragraph".
    * Any other non-blank line continues the current block. This joins a
      paragraph that is hard-wrapped over several lines back together, and
      attaches a list item's wrapped continuation lines to that item.

    Args:
        text: The reply, as Markdown or plain text.

    Returns:
        The blocks in order. Each block's lines are joined with single spaces
        and surrounding whitespace is removed. Empty blocks are left out.

    Example:
        >>> prose_blocks("Intro line\\nwrapped here\\n\\n- one\\n- two")
        ['Intro line wrapped here', '- one', '- two']
    """
    blocks: list[str] = []
    current: list[str] = []

    def flush() -> None:
        """Close the block being collected (if any) and add it to ``blocks``."""
        if current:
            blocks.append(" ".join(current).strip())
            current.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
        elif _LIST_ITEM.match(line):
            flush()
            current.append(stripped)
        else:
            current.append(stripped)
    flush()
    return [b for b in blocks if b]


def check_response(text: str, max_words: int = DEFAULT_MAX_WORDS) -> GuardrailReport:
    """Check a coach reply for prose blocks that look like ghostwritten text.

    Args:
        text: The coach's reply.
        max_words: The most words a single prose block may have. Words are
            counted by splitting on whitespace, so Markdown symbols and
            list markers count as words too.

    Returns:
        A :class:`GuardrailReport` listing every block over ``max_words``.
        Check ``report.passed`` for the verdict or ``report.summary()`` for
        a printable line.
    """
    long_blocks = [b for b in prose_blocks(text) if len(b.split()) > max_words]
    return GuardrailReport(long_blocks=long_blocks, max_words=max_words)
