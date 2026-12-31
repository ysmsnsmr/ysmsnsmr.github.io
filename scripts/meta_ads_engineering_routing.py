"""Build separate Engineering news and reference candidates for one citation origin."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

from meta_ads_engineering_article import (
    EngineeringArticle,
    EngineeringArticleError,
    canonical_engineering_article_url,
)
from meta_ads_engineering_relevance import EngineeringRelevance

NEWS_MAX_AGE_DAYS = 365


@dataclass(frozen=True)
class EngineeringRoutes:
    news_candidates: tuple[EngineeringArticle, ...]
    official_references: tuple[str, ...]


def route_engineering_citations(
    cited_urls: Iterable[str],
    verified_articles: Mapping[str, EngineeringArticle],
    classify: Callable[[EngineeringArticle], EngineeringRelevance],
    *,
    as_of: date,
) -> EngineeringRoutes:
    """Route links from one unofficial article using an explicit UTC scan date.

    The caller supplies only that article's extracted links and any available
    validated documents (indexed by canonical URL). No requests or writes are
    made here apart from the caller-supplied relevance classifier.
    """
    cutoff = as_of - timedelta(days=NEWS_MAX_AGE_DAYS)
    seen: set[str] = set()
    news: list[EngineeringArticle] = []
    references: list[str] = []
    for cited_url in cited_urls:
        try:
            canonical = canonical_engineering_article_url(cited_url)
        except EngineeringArticleError:
            continue
        if canonical in seen:
            continue
        seen.add(canonical)
        article = verified_articles.get(canonical)
        if article is None or article.url != canonical or article.published_date > as_of:
            continue
        if classify(article).decision != "candidate":
            continue

        references.append(canonical)
        if article.published_date >= cutoff:
            news.append(article)
    return EngineeringRoutes(tuple(news), tuple(references))
