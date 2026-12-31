"""Opt-in Engineering relevance adapter; not registered with the collector."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import re
from typing import Any, Literal

from meta_ads_engineering_article import EngineeringArticle

SOURCE_ID = "meta-engineering-discovered"
_ADS_SIGNAL = re.compile(
    r"\b(?:meta\s+ads\b|advantage\+(?!\w)|"
    r"(?:ads?|advertising)[\s-]+(?:retrieval|ranking|recommendations?|delivery|"
    r"serving|measurement|targeting|attribution|optimization|optimisation|models?)\b)",
    re.IGNORECASE,
)

JevClassifier = Callable[[dict[str, Any], dict[str, Any]], tuple[str, list[str]]]


@dataclass(frozen=True)
class EngineeringRelevance:
    decision: Literal["candidate", "excluded", "hold"]
    reason: str


def classify_engineering_relevance(
    article: EngineeringArticle, jev_classifier: JevClassifier | None
) -> EngineeringRelevance:
    """Use a conservative prefilter before the existing Jev ads-relevance question."""
    if not any(_ADS_SIGNAL.search(field) for field in (article.title, article.description)):
        return EngineeringRelevance("excluded", "no-explicit-ads-signal")
    if jev_classifier is None:
        return EngineeringRelevance("hold", "jev-disabled")

    # The production adapter uses the fingerprint only to label diagnostics;
    # its request builder sends the bounded title and description, not this ID.
    fingerprint = sha256("\n".join(
        (article.url, article.published_date.isoformat(), article.title, article.description)
    ).encode("utf-8")).hexdigest()
    status, evidence = jev_classifier(
        {"id": SOURCE_ID},
        {"title": article.title, "sourceContext": article.description, "fingerprint": fingerprint},
    )
    if status == "drop" and evidence == ["jev:unrelated"]:
        return EngineeringRelevance("excluded", "jev:unrelated")
    if status == "included" and evidence in (["jev:direct_impact"], ["jev:strategic_signal"]):
        return EngineeringRelevance("candidate", evidence[0])
    if status == "included" and evidence == ["jev:unclear"]:
        return EngineeringRelevance("hold", "jev:unclear")
    return EngineeringRelevance("hold", "unexpected-jev-result")


def engineering_jev_from_environment(
    timeout: float, stats: dict[str, Any] | None = None
) -> Callable[[EngineeringArticle], EngineeringRelevance]:
    """Explicitly opt in to the same Jev provider, question and failure handling."""
    from meta_ads_personal_feed import _jev_publication_from_environment

    jev_classifier = _jev_publication_from_environment(timeout, stats)
    return lambda article: classify_engineering_relevance(article, jev_classifier)
