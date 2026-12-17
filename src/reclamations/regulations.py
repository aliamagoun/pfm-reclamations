"""Lecture des règlements Markdown : un article par titre « ## CODE : Titre »."""

import re
from dataclasses import dataclass

from reclamations.config import DATA_DIR

_ARTICLE = re.compile(r"^## ([A-Z]+-\d+) : (.+)$", re.MULTILINE)


@dataclass(frozen=True)
class Article:
    article: str
    doc: str
    title: str
    content: str


def load_articles() -> list[Article]:
    articles = []
    for path in sorted((DATA_DIR / "regulations").glob("*.md")):
        text = path.read_text("utf-8")
        doc = text.splitlines()[0].removeprefix("# ").strip()
        matches = list(_ARTICLE.finditer(text))
        for match, following in zip(matches, [*matches[1:], None], strict=True):
            end = following.start() if following else len(text)
            articles.append(Article(match.group(1), doc, match.group(2).strip(),
                                    text[match.end():end].strip()))
    return articles
