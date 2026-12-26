"""Light markdown to plain text.

CRM timeline comments do not render markdown, and an LLM loves ``**bold**``
and ``# headers``. This strips structural markers (headers, emphasis, inline
code, links, horizontal rules) and keeps the content: text, bullets, numbered
steps, line breaks and emoji.
"""

from __future__ import annotations

import re

_HEADER = re.compile(r"^#{1,6}[ \t]+", re.MULTILINE)
_HR = re.compile(r"^[ \t]*(?:-{3,}|\*{3,}|_{3,})[ \t]*$", re.MULTILINE)
_BOLD_STAR = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_BOLD_UNDER = re.compile(r"__(.+?)__", re.DOTALL)
# Italic needs the marker to hug a character, so "* item" bullets and
# snake_case identifiers survive.
_ITALIC_STAR = re.compile(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?!\w)")
_ITALIC_UNDER = re.compile(r"(?<![\w_])_(?!\s)([^_\n]+?)(?<!\s)_(?!\w)")
_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def markdown_to_plain(markdown: str) -> str:
    text = _LINK.sub(r"\1 (\2)", markdown)
    text = _HEADER.sub("", text)
    text = _HR.sub("", text)
    text = _BOLD_STAR.sub(r"\1", text)
    text = _BOLD_UNDER.sub(r"\1", text)
    text = _ITALIC_STAR.sub(r"\1", text)
    text = _ITALIC_UNDER.sub(r"\1", text)
    return _INLINE_CODE.sub(r"\1", text)
