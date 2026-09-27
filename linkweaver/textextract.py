"""Turn blog-post HTML into matchable text, keeping track of what's already linked."""

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser

SKIP_TAGS = {"head", "title", "h1", "script", "style", "pre", "code", "noscript", "svg", "figure"}
BLOCK_TAGS = {
    "p", "div", "br", "li", "ul", "ol", "h2", "h3", "h4", "h5", "h6",
    "blockquote", "table", "tr", "td", "th", "section", "article", "hr",
}


@dataclass
class ExtractedText:
    text: str  # prose outside of <a> tags; block boundaries become newlines
    hrefs: list[str] = field(default_factory=list)


class _Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hrefs: list[str] = []
        self.skip_depth = 0
        self.link_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip_depth += 1
        elif tag == "a":
            self.link_depth += 1
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)
            # Linked text is excluded; the line breaks stop phrases matching
            # across the gap, and the marker keeps context snippets readable.
            self.parts.append("\n[…]\n")
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
        elif tag == "a":
            self.link_depth = max(0, self.link_depth - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.skip_depth or self.link_depth:
            return
        self.parts.append(data)


def extract(html: str) -> ExtractedText:
    parser = _Extractor()
    parser.feed(html)
    parser.close()
    lines = (" ".join(chunk.split()) for chunk in "".join(parser.parts).split("\n"))
    return ExtractedText(text="\n".join(line for line in lines if line), hrefs=parser.hrefs)
