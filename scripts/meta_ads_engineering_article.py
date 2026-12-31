"""Validate an individual Engineering at Meta article without making requests."""

from dataclasses import dataclass
from datetime import date, datetime, timezone
from html.parser import HTMLParser
import re
from urllib.parse import parse_qsl, urlsplit

HOST = "engineering.fb.com"
ARTICLE_PATH = re.compile(r"/(20[0-9]{2})/([0-9]{2})/([0-9]{2})/([a-z0-9-]+)/([a-z0-9-]+)/?")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:[0-9]{2})")
MONTHS = "january february march april may june july august september october november december".split()


class EngineeringArticleError(ValueError):
    """The URL or document does not establish a verified article."""


@dataclass(frozen=True)
class EngineeringArticle:
    url: str
    title: str
    description: str
    published_date: date


def canonical_engineering_article_url(value: str) -> str:
    """Accept exact HTTPS host and dated article paths; remove tracking only."""
    if len(value) > 2048 or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        raise EngineeringArticleError("Invalid Engineering article URL")
    try:
        parts = urlsplit(value)
        match = ARTICLE_PATH.fullmatch(parts.path)
        if parts.scheme != "https" or parts.netloc.lower() != HOST or not match:
            raise ValueError
        date(*map(int, match.groups()[:3]))
        if any(
            not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "_sp", "mc_cid", "mc_eid"}
            for key, _ in parse_qsl(parts.query, keep_blank_values=True, max_num_fields=24)
        ):
            raise ValueError
    except ValueError:
        raise EngineeringArticleError("Invalid Engineering article URL") from None
    return f"https://{HOST}{parts.path.rstrip('/')}/"


class _ArticleMarkup(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.canonical: list[str] = []
        self.meta: dict[str, list[str]] = {}
        self.headings: list[str] = []
        self.dates: list[tuple[str, str]] = []
        self._heading: list[str] | None = None
        self._date: tuple[str, list[str]] | None = None

    def handle_starttag(self, tag, attrs):
        values = {key: value or "" for key, value in attrs}
        if tag == "link" and "canonical" in values.get("rel", "").lower().split():
            self.canonical.append(values.get("href", ""))
        elif tag == "meta":
            key = values.get("property", "").lower()
            if key in {"og:url", "og:description", "article:published_time"}:
                self.meta.setdefault(key, []).append(values.get("content", ""))
        elif tag == "h1":
            self._heading = []
        # Recommendation cards also use "published", but not this byline pair.
        elif tag == "time" and {"published", "updated"} <= set(values.get("class", "").split()):
            self._date = (values.get("datetime", ""), [])

    def handle_data(self, data):
        if self._heading is not None:
            self._heading.append(data)
        if self._date is not None:
            self._date[1].append(data)

    def handle_endtag(self, tag):
        if tag == "h1" and self._heading is not None:
            self.headings.append(" ".join("".join(self._heading).split()))
            self._heading = None
        if tag == "time" and self._date is not None:
            self.dates.append((self._date[0], " ".join("".join(self._date[1]).split())))
            self._date = None


def _one(values: list[str], field: str) -> str:
    unique = {" ".join(value.split()) for value in values}
    if len(unique) != 1 or "" in unique:
        raise EngineeringArticleError(f"Missing or inconsistent {field}")
    return unique.pop()


def validate_engineering_article(
    discovered_url: str, final_url: str, markup: str, *, as_of: date | None = None
) -> EngineeringArticle:
    """Validate a previously fetched HTML response; the caller owns transport safety."""
    url = canonical_engineering_article_url(discovered_url)
    if canonical_engineering_article_url(final_url) != url:
        raise EngineeringArticleError("Final URL does not match discovered article")
    parser = _ArticleMarkup()
    parser.feed(markup)
    parser.close()
    for values in (parser.canonical, parser.meta.get("og:url", [])):
        if not values or any(canonical_engineering_article_url(value) != url for value in values):
            raise EngineeringArticleError("Canonical or Open Graph URL does not match article")
    title = _one([value for value in parser.headings if value], "headline")
    description = _one(parser.meta.get("og:description", []), "description")
    timestamp = _one(parser.meta.get("article:published_time", []), "published time")
    if not parser.dates or not TIMESTAMP.fullmatch(timestamp):
        raise EngineeringArticleError("Missing or invalid publication date")
    try:
        published = datetime.fromisoformat(timestamp.replace("Z", "+00:00")).date()
        url_date = date.fromisoformat(urlsplit(url).path[1:11].replace("/", "-"))
        if published != url_date:
            raise ValueError
        for machine_date, label in parser.dates:
            visible = re.fullmatch(r"([a-z]+) ([0-9]{1,2}), ([0-9]{4})", label.lower())
            if not visible or machine_date != published.isoformat():
                raise ValueError
            month, day, year = visible.groups()
            if date(int(year), MONTHS.index(month) + 1, int(day)) != published:
                raise ValueError
    except ValueError:
        raise EngineeringArticleError("Invalid or mismatched publication date") from None
    if published > (as_of if as_of is not None else datetime.now(timezone.utc).date()):
        raise EngineeringArticleError("Publication date is in the future")
    return EngineeringArticle(url, title[:280], description[:3500], published)
