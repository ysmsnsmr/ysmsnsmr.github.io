"""Official sitemap discovery and resumable, metadata-only Engineering work queue."""

from collections.abc import Callable
from copy import deepcopy
from datetime import date, datetime, timedelta
import re
from time import monotonic
from urllib.parse import urlsplit

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from xml.etree.ElementTree import ParseError

from meta_ads_engineering_article import (
    EngineeringArticle, canonical_engineering_article_url, validate_engineering_article,
)
from meta_ads_engineering_relevance import EngineeringRelevance
from meta_ads_engineering_routing import NEWS_MAX_AGE_DAYS
from meta_ads_tracker_contract import ContractError

ROOT = "https://engineering.fb.com"
INDEX = ROOT + "/sitemap_index.xml"
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
POST_SITEMAP = re.compile(r"https://engineering\.fb\.com/post-sitemap[0-9]*\.xml")
MARKER = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-][0-9]{2}:[0-9]{2}))?")
TIME_BUDGET_SECONDS = 60.0
RETRYABLE = (ContractError, ValueError, OSError)


def _valid_marker(value):
    if not isinstance(value, str) or not MARKER.fullmatch(value):
        raise ValueError("Invalid Engineering sitemap timestamp")
    datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


def article_date(url: str) -> date:
    return date.fromisoformat(urlsplit(url).path[1:11].replace("/", "-"))


def _canonical(value):
    if not isinstance(value, str) or len(value) > 2048 or canonical_engineering_article_url(value) != value:
        raise ValueError("Noncanonical Engineering citation")
    return value


def validate_engineering_queue(value, sources: set[str]) -> None:
    if not isinstance(value, dict) or set(value) != {"entries", "citations"}:
        raise ValueError("Invalid Engineering queue")
    if not isinstance(value["entries"], dict) or not isinstance(value["citations"], dict):
        raise ValueError("Invalid Engineering queue shape")
    for url, entry in value["entries"].items():
        _canonical(url)
        if not isinstance(entry, dict) or set(entry) != {"lastmod", "state", "attemptedAt"}:
            raise ValueError("Invalid Engineering queue item")
        if entry["state"] not in ("pending", "candidate", "hold", "excluded"):
            raise ValueError("Invalid Engineering queue status")
        for field in ("lastmod", "attemptedAt"):
            if entry[field] is not None:
                _valid_marker(entry[field])
    for source, records in value["citations"].items():
        if source not in sources or not isinstance(records, dict):
            raise ValueError("Invalid Engineering citation source")
        for key, links in records.items():
            if not isinstance(key, str) or not key or len(key) > 2048 or not isinstance(links, list):
                raise ValueError("Invalid Engineering citation origin")
            if len(links) != len({_canonical(link) for link in links}):
                raise ValueError("Duplicate Engineering citation")


def _xml(markup: str, tag: str):
    try:
        root = ElementTree.fromstring(markup)
    except (ParseError, DefusedXmlException) as error:
        raise ValueError("Invalid Engineering sitemap XML") from error
    if root.tag != SITEMAP_NS + tag:
        raise ValueError("Unexpected Engineering sitemap format")
    return root


def _catalog(fetch, interested):
    index = _xml(fetch(INDEX, True), "sitemapindex")
    urls = dict.fromkeys(entry.text for entry in index.findall("./" + SITEMAP_NS + "sitemap/" + SITEMAP_NS + "loc")
                        if entry.text and POST_SITEMAP.fullmatch(entry.text))
    if not urls:
        raise ValueError("No official article sitemap")
    entries = {}
    for url in urls:
        doc = _xml(fetch(url, True), "urlset")
        for row in doc.findall(SITEMAP_NS + "url"):
            value = row.findtext(SITEMAP_NS + "loc", "")
            try:
                canonical = canonical_engineering_article_url(value)
            except ValueError:
                continue
            if len(canonical) > 2048 or not interested(canonical):
                continue
            stamp = row.findtext(SITEMAP_NS + "lastmod")
            if stamp:
                try:
                    stamp = _valid_marker(stamp)
                except ValueError:
                    stamp = None
            if canonical not in entries or (stamp or "") > (entries[canonical] or ""):
                entries[canonical] = stamp
    return entries


def run_engineering_queue(
    previous: dict,
    citations: dict,
    fetch_body: Callable[[str, bool, float], str],
    classify: Callable[[EngineeringArticle], EngineeringRelevance],
    *,
    as_of: date,
    generated_at: str,
    excluded: set[str],
    clock=monotonic,
) -> tuple[dict, list[tuple[EngineeringArticle, EngineeringRelevance]], set[str], dict]:
    """Start work until the time budget expires; unattempted/failed items stay pending."""
    cutoff = as_of - timedelta(days=NEWS_MAX_AGE_DAYS)
    deadline = clock() + TIME_BUDGET_SECONDS
    entries = deepcopy(previous)
    cited = {url for items in citations.values() for urls in items.values() for url in urls}

    def interested(url):
        published = article_date(url)
        return url not in excluded and published <= as_of and (published >= cutoff or url in cited)

    entries = {url: entry for url, entry in entries.items() if interested(url)}
    stats = {"attemptedLinks": 0, "rejectedLinks": 0, "validItems": 0, "deferredLinks": 0, "isolatedFailure": False}

    def fetch(url, xml):
        remaining = deadline - clock()
        if remaining <= 0:
            raise TimeoutError("Engineering collection budget exhausted")
        return fetch_body(url, xml, min(5.0, remaining))

    # A failed/partial index read cannot reset lastmod markers or discard backlog.
    try:
        catalog = _catalog(fetch, interested)
    except RETRYABLE:
        stats["isolatedFailure"] = True
        catalog = {}
    for url in cited:
        if interested(url):
            entries.setdefault(url, {"lastmod": None, "state": "pending", "attemptedAt": None})
    for url, stamp in catalog.items():
        entry = entries.get(url)
        if entry is None or (stamp is not None and entry["lastmod"] != stamp):
            entries[url] = {"lastmod": stamp, "state": "pending", "attemptedAt": None}
    pending = sorted((url for url in entries if entries[url]["state"] == "pending"),
                     key=lambda url: (entries[url]["attemptedAt"] or "", -article_date(url).toordinal(), url))
    stats["discoveredLinks"] = len(pending)
    news = []
    rejected = set()
    for url in pending:
        if clock() >= deadline:
            break
        entry = entries[url]
        entry["attemptedAt"] = generated_at
        stats["attemptedLinks"] += 1
        try:
            body = fetch(url, False)
            article = validate_engineering_article(url, url, body, as_of=as_of)
            stats["validItems"] += 1
            if clock() >= deadline:
                break
            decision = classify(article)
        except RETRYABLE:
            stats["rejectedLinks"] += 1
            continue
        entry["state"] = decision.decision
        if decision.decision != "candidate":
            rejected.add(url)
        elif article.published_date >= cutoff:
            news.append((article, decision))
    stats["deferredLinks"] = sum(entry["state"] == "pending" for entry in entries.values())
    return entries, news, rejected, stats
