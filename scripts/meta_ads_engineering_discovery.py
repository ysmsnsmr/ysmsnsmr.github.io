"""Discover Engineering citations inside an unofficial article, without fetching."""

from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlsplit

from meta_ads_engineering_article import EngineeringArticleError, canonical_engineering_article_url

_VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
_EXCLUDED_TAGS = frozenset({"aside", "nav", "header", "footer", "script", "style", "template", "noscript"})
_EXCLUDED_TOKENS = frozenset({"sidebar", "menu", "navigation", "related", "share", "sharing", "social-share", "comments", "advertisement"})
_CITATION_TOKENS = frozenset({"post-sources", "article-sources", "article-references", "post-references", "footnotes"})


@dataclass(frozen=True)
class _Frame:
    tag: str
    tokens: frozenset[str]
    primary_article: bool
    excluded: bool


class _EngineeringLinks(HTMLParser):
    def __init__(self, host: str) -> None:
        super().__init__(convert_charrefs=True)
        self.host = host
        self.stack: list[_Frame] = []
        self.links: dict[str, None] = {}
        self.article_seen = False

    def handle_starttag(self, tag, attrs):
        values = {key: value or "" for key, value in attrs}
        tokens = frozenset((values.get("class", "") + " " + values.get("id", "")).lower().split())
        excluded = (
            tag in _EXCLUDED_TAGS
            or values.get("role", "").lower() in {"navigation", "complementary", "banner", "contentinfo"}
            or "hidden" in values
            or values.get("aria-hidden", "").lower() == "true"
            or bool(tokens & _EXCLUDED_TOKENS)
            or any(part.startswith(("related-", "related_", "recommended-", "sidebar-", "share-")) for part in tokens)
        )
        if tag == "article" and not self.article_seen and not excluded and not any(frame.excluded for frame in self.stack):
            primary = self.article_seen = True
        else:
            primary = False
            if tag == "article":
                excluded = True
        if tag == "a" and not excluded and self._is_editorial():
            try:
                self.links.setdefault(canonical_engineering_article_url(values.get("href", "")), None)
            except EngineeringArticleError:
                pass
        if tag not in _VOID:
            self.stack.append(_Frame(tag, tokens, primary, excluded))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def _is_editorial(self) -> bool:
        if any(frame.excluded for frame in self.stack):
            return False
        if any(frame.primary_article for frame in self.stack):
            return any(
                frame.tag in {"p", "blockquote", "cite"} or frame.tokens & _CITATION_TOKENS
                for frame in self.stack
            )

        # Some publishers do not use <article>. Require their observed body
        # containers in order, not a whole-page or generic <main> fallback.
        def has_chain(*tokens: str) -> bool:
            frames = iter(self.stack)
            return all(any(token in frame.tokens for frame in frames) for token in tokens)

        if self.host == "www.krick.com":
            return has_chain("news-single", "article-type-blog", "newscontent", "ce-text") and any(
                frame.tag in {"p", "blockquote", "cite"} for frame in self.stack
            )
        if self.host == "gigazine.net":
            return has_chain("article", "cntimage")
        return False


def discover_engineering_citations(origin_url: str, markup: str) -> tuple[str, ...]:
    """Return unique canonical Engineering URLs in first citation order."""
    parser = _EngineeringLinks(urlsplit(origin_url).hostname or "")
    parser.feed(markup)
    parser.close()
    return tuple(parser.links)
