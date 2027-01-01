#!/usr/bin/env python3
"""Build the personal Meta Ads feed from configured public sources.

The feed intentionally records source provenance rather than trying to decide
whether a reader should act. Direct RSS/API sources must all fetch, parse, and
validate before either the state or public feed file is replaced. Optional
official pages discovered inside a direct source are rejected independently.
"""

from __future__ import annotations

import argparse
import copy
import email.utils
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import xml.etree.ElementTree as StandardElementTree
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from defusedxml import ElementTree as SafeElementTree
from defusedxml.common import DefusedXmlException

from meta_ads_engineering_article import EngineeringArticleError, canonical_engineering_article_url
from meta_ads_engineering_discovery import discover_engineering_citations
from meta_ads_engineering_queue import article_date, run_engineering_queue, validate_engineering_queue
from meta_ads_engineering_relevance import SOURCE_ID as ENGINEERING_SOURCE_ID, classify_engineering_relevance
from meta_ads_engineering_routing import NEWS_MAX_AGE_DAYS
from meta_ads_tracker_collect import SourceFetchError, _request as bounded_request
from meta_ads_tracker_contract import ContractError, _expect_hostname, _expect_https_url, _expect_identifier
from meta_ads_tracker_publication import write_json
from meta_ads_personal_feed_presentation import (
    PresentationError,
    request_english_presentation_strict,
    request_openai_locale_presentation,
    request_openai_japanese_backfill,
    request_plaintext_presentation,
    request_presentation,
)
from experiment_meta_ads_jev_ads_relevance_shadow import (
    JevRequestError,
    QUESTION_SET_VERSION as JEV_QUESTION_SET_VERSION,
    REQUESTED_MODEL_ID as JEV_REQUESTED_MODEL_ID,
    build_request as build_jev_request,
    extract_answer as extract_jev_answer,
    post_jev_request,
)


SOURCE_SCHEMA_VERSION = "meta-ads-personal-feed-sources/v8"
STATE_SCHEMA_VERSION = "meta-ads-personal-feed-state/v2"
LEGACY_STATE_SCHEMA_VERSION = "meta-ads-personal-feed-state/v1"
STATE_V3_SCHEMA_VERSION = "meta-ads-personal-feed-state/v3"
STATE_V4_SCHEMA_VERSION = "meta-ads-personal-feed-state/v4"
STATE_V5_SCHEMA_VERSION = "meta-ads-personal-feed-state/v5"
FEED_SCHEMA_VERSION = "meta-ads-personal-feed/v2"
LEGACY_FEED_SCHEMA_VERSION = "meta-ads-personal-feed/v1"
FEED_V3_SCHEMA_VERSION = "meta-ads-personal-feed/v3"
FEED_V4_SCHEMA_VERSION = "meta-ads-personal-feed/v4"
FEED_V5_SCHEMA_VERSION = "meta-ads-personal-feed/v5"
PRESENTATION_SCHEMA_VERSION = "meta-ads-personal-feed-presentation/v1"
BILINGUAL_PRESENTATION_SCHEMA_VERSION = "meta-ads-personal-feed-presentation/v2"
BILINGUAL_PRESENTATION_FIELDS_SCHEMA_VERSION = "meta-ads-personal-feed-presentation/v3"
DEFAULT_PRESENTATION_GENERATOR_REVISION = "bilingual-v1"
LEGACY_RELEVANCE_REVISION = "legacy-v2"
DEFAULT_V3_SCHEMA = Path(__file__).resolve().parent / "schemas/meta_ads_personal_feed_v3.schema.json"
DEFAULT_V4_SCHEMA = Path(__file__).resolve().parent / "schemas/meta_ads_personal_feed_v4.schema.json"
DEFAULT_V5_SCHEMA = Path(__file__).resolve().parent / "schemas/meta_ads_personal_feed_v5.schema.json"
DEFAULT_CONFIG = Path("config/meta_ads_personal_feed_sources.json")
DEFAULT_MANUAL_EXCLUSIONS = Path("config/meta_ads_personal_feed_manual_exclusions.json")
DEFAULT_STATE = Path("data/meta_ads_personal_feed_state.json")
DEFAULT_OUTPUT = Path("meta-ads-updates/personal-feed.json")
MANUAL_EXCLUSIONS_SCHEMA_VERSION = "meta-ads-personal-feed-manual-exclusions/v1"
TRACKING_QUERY_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}
RSS_BLOCK_TAG = re.compile(r"</?(?:article|blockquote|br|div|h[1-6]|li|ol|p|section|ul)\b[^>]*>", flags=re.IGNORECASE)
RSS_TAG = re.compile(r"<[^>]+>")
RSS_NONCONTENT_TAG = re.compile(r"<(?:noscript|script|style)\b[^>]*>.*?</(?:noscript|script|style)\s*>", flags=re.IGNORECASE | re.DOTALL)
SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+|(?<=[。！？])")
PARSER_TYPES = {"rss", "github_releases", "adsuploader_blog_html"}
CONTENT_TYPES = {
    "rss": ["application/rss+xml", "application/xml", "text/xml"],
    "github_releases": ["application/json"],
    "adsuploader_blog_html": ["text/html"],
    "meta_business_news_html": ["text/html"],
    "meta_business_help_html": ["text/html"],
    "meta_developer_blog_html": ["text/html"],
    "meta_engineering_html": ["text/html"],
}
PRESENTATION_STATUSES = {"generated", "pending"}
BILINGUAL_PRESENTATION_STATUSES = {"machine", "missing", "reviewed"}
PRESENTATION_FIELDS = ("shortHeadline", "summary")
PRESENTATION_PATHS = {"strict_json_schema", "plaintext_fallback", "legacy"}
SUPPORTED_LOCALES = ("en", "ja")
PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION = "meta-ads-personal-feed-presentation-retry/v2"
LEGACY_PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION = "meta-ads-personal-feed-presentation-retry/v1"
LEGACY_UNKNOWN_PROVIDER_ERROR_CODE = "legacy_unknown"
JSON_VALIDATE_FAILED_PROVIDER_ERROR_CODE = "json_validate_failed"
PRESENTATION_RETRY_MAX_FAILURES = 5
PRESENTATION_RETRY_BASE_DELAY_SECONDS = 3600
PRESENTATION_RETRY_MAX_DELAY_SECONDS = 7 * 24 * 3600
PLATFORM_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PARSER_VERSION = "meta-ads-personal-feed-parser/v4"
MAX_ARTICLE_PAGE_FETCHES_PER_SOURCE = 10
MAX_ARTICLE_PAGE_FETCH_SECONDS = 5.0
MAX_ARTICLE_PAGE_BYTES = 1_048_576
PUBLICATION_STATUSES = {"included", "drop"}
PUBLICATION_INCLUDED = "included"
JEV_RELEVANCE_CHOICES = {"direct_impact", "strategic_signal", "unrelated", "unclear"}
JEV_PUBLICATION_STATUS = {
    "direct_impact": PUBLICATION_INCLUDED,
    "strategic_signal": PUBLICATION_INCLUDED,
    "unclear": PUBLICATION_INCLUDED,
    "unrelated": "drop",
}
# v4 remains readable while existing public files and state are migrated.
LEGACY_LANES = {"action", "watch", "drop"}
LEGACY_PUBLIC_LANES = {"action", "watch"}

ACTION_TERMS = (
    "ads manager", "meta ads", "facebook ads", "instagram ads", "ad placement", "placements",
    "ad set", "targeting", "audience", "measurement", "attribution", "marketing api",
    "business sdk", "conversion api", "conversions api", "meta pixel", "facebook pixel", "placement",
    "advantage+", "automatic events", "reply to keywords", "meta advertising",
)
STRATEGIC_SIGNAL_TERMS = (
    "ai agent", "artificial intelligence", "generative ai", "ai model", "ai-powered assistant",
    "meta ai", "commerce", "marketplace", "purchase", "payment", "payments", "business messaging",
    "business tools", "creator monetization", "marketing guide", "holiday marketing",
)
DROP_TERMS = (
    "account security", "two-step verification", "passkey", "teen account", "teen accounts", "under-16",
    "age verification", "settlement", "lawsuit", "safety enforcement", "account removal",
)
COMPETITOR_ONLY_TERMS = ("chatgpt ads", "openai ads")
RELEVANCE_TERMS = ACTION_TERMS + STRATEGIC_SIGNAL_TERMS


def _expect_keys(value: Any, expected: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != expected:
        raise ContractError(f"{label} keys must be exactly {', '.join(sorted(expected))}")
    return value


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{label} must be a non-empty string")
    return value.strip()


def _limit(value: Any, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ContractError(f"{label} must be an integer between {minimum} and {maximum}")
    return value


def _timestamp(value: Any, label: str, *, nullable: bool = False) -> str | None:
    if nullable and value is None:
        return None
    text = _text(value, label)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as error:
        raise ContractError(f"{label} must be an ISO timestamp") from error
    if parsed.tzinfo is None:
        raise ContractError(f"{label} must include a timezone")
    return text


def _date(value: Any, label: str, *, nullable: bool = False) -> str | None:
    if nullable and value is None:
        return None
    text = _text(value, label)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            from datetime import date
            parsed_date = date.fromisoformat(text)
        except ValueError as error:
            raise ContractError(f"{label} must be YYYY-MM-DD") from error
        return parsed_date.isoformat()
    return parsed.date().isoformat()


def _validate_match(value: Any, parser: str, label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not isinstance(value.get("kind"), str):
        raise ContractError(f"{label} must include a supported kind")
    kind = value["kind"]
    if kind == "all":
        return _expect_keys(value, {"kind"}, label)
    if kind == "all_groups":
        expected_keys = {"kind", "groups"}
        if "groupSearchFields" in value:
            expected_keys.add("groupSearchFields")
        payload = _expect_keys(value, expected_keys, label)
        groups = payload["groups"]
        if not isinstance(groups, list) or len(groups) < 2:
            raise ContractError(f"{label}.groups must contain at least two groups")
        for index, group in enumerate(groups):
            if not isinstance(group, list) or not group or len(group) != len(set(group)):
                raise ContractError(f"{label}.groups[{index}] must be a unique non-empty array")
            for term in group:
                _text(term, f"{label}.groups[{index}] term")
        fields = payload.get("groupSearchFields")
        if fields is not None:
            if not isinstance(fields, list) or len(fields) != len(groups):
                raise ContractError(f"{label}.groupSearchFields must have one field per group")
            if any(field not in {"title", "title_and_context"} for field in fields):
                raise ContractError(f"{label}.groupSearchFields values must be title or title_and_context")
        return payload
    if kind == "any_terms":
        payload = _expect_keys(value, {"kind", "terms"}, label)
        terms = payload["terms"]
        if not isinstance(terms, list) or not terms or len(terms) != len(set(terms)):
            raise ContractError(f"{label}.terms must be a unique non-empty array")
        for term in terms:
            _text(term, f"{label}.terms value")
        return payload
    if kind == "rss_category":
        if parser != "rss":
            raise ContractError(f"{label}.kind rss_category requires an rss parser")
        payload = _expect_keys(value, {"kind", "categories"}, label)
        categories = payload["categories"]
        if not isinstance(categories, list) or not categories or len(categories) != len(set(categories)):
            raise ContractError(f"{label}.categories must be a unique non-empty array")
        for category in categories:
            _text(category, f"{label}.categories value")
        return payload
    if kind == "rss_category_and_terms":
        if parser != "rss":
            raise ContractError(f"{label}.kind rss_category_and_terms requires an rss parser")
        payload = _expect_keys(value, {"kind", "categories", "terms"}, label)
        categories = payload["categories"]
        terms = payload["terms"]
        if not isinstance(categories, list) or not categories or len(categories) != len(set(categories)):
            raise ContractError(f"{label}.categories must be a unique non-empty array")
        if not isinstance(terms, list) or not terms or len(terms) != len(set(terms)):
            raise ContractError(f"{label}.terms must be a unique non-empty array")
        for category in categories:
            _text(category, f"{label}.categories value")
        for term in terms:
            _text(term, f"{label}.terms value")
        return payload
    raise ContractError(f"{label}.kind is unsupported")


def _validate_platforms(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value or len(value) != len(set(value)):
        raise ContractError(f"{label} must be a unique non-empty array")
    for platform in value:
        _text(platform, f"{label} value")
    return value


def _validate_platform_ids(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not value or len(value) != len(set(value)):
        raise ContractError(f"{label} must be a unique non-empty array")
    for platform_id in value:
        if not isinstance(platform_id, str) or not PLATFORM_ID_RE.fullmatch(platform_id):
            raise ContractError(f"{label} values must be lowercase hyphenated identifiers")
    return value


def _validate_transport(source: dict[str, Any], label: str, fetch_url: str | None = None) -> dict[str, Any]:
    fields = {"allowedFetchHosts", "allowedContentHosts", "maxResponseBytes", "maxRedirects"}
    if source.get("parser") != "meta_engineering_html":
        fields.add("maxItems")
    transport = _expect_keys(
        source["transport"],
        fields,
        f"{label}.transport",
    )
    for field in ("allowedFetchHosts", "allowedContentHosts"):
        hosts = transport[field]
        if not isinstance(hosts, list) or not hosts or len(hosts) != len(set(hosts)):
            raise ContractError(f"{label}.transport.{field} must be a unique non-empty array")
        for host in hosts:
            _expect_hostname(host, f"{label}.transport.{field} host")
    if fetch_url is not None and urlsplit(fetch_url).hostname not in transport["allowedFetchHosts"]:
        raise ContractError(f"{label}.fetchUrl host must be allowed")
    _limit(transport["maxResponseBytes"], f"{label}.transport.maxResponseBytes", 1, 16 * 1024 * 1024)
    _limit(transport["maxRedirects"], f"{label}.transport.maxRedirects", 0, 5)
    if "maxItems" in fields:
        _limit(transport["maxItems"], f"{label}.transport.maxItems", 1, 100)
    return transport


def _all_sources(config: dict[str, Any]) -> list[dict[str, Any]]:
    return [*config["sources"], *config["discoveredSources"]]


def validate_config(payload: Any) -> dict[str, Any]:
    config = _expect_keys(payload, {"schemaVersion", "policies", "sources", "discoveredSources"}, "personal feed config")
    if config["schemaVersion"] != SOURCE_SCHEMA_VERSION:
        raise ContractError(f"personal feed config schemaVersion must be {SOURCE_SCHEMA_VERSION}")
    policies = _expect_keys(
        config["policies"],
        {"persistRawResponseBody", "historyRetentionDays", "maxPublishedItems", "freshness", "bilingualPresentation"},
        "personal feed policies",
    )
    if policies["persistRawResponseBody"] is not False:
        raise ContractError("personal feed must not persist raw response bodies")
    _limit(policies["historyRetentionDays"], "personal feed policies.historyRetentionDays", 1, 730)
    _limit(policies["maxPublishedItems"], "personal feed policies.maxPublishedItems", 1, 500)
    freshness = _expect_keys(policies["freshness"], {"maxItemAgeDays"}, "personal feed policies.freshness")
    _limit(freshness["maxItemAgeDays"], "personal feed policies.freshness.maxItemAgeDays", 1, 3650)
    presentation = _expect_keys(
        policies["bilingualPresentation"],
        {
            "maxRequestsPerRun",
            "maxInputChars",
            "shortHeadlineMaxChars",
            "summaryMaxChars",
            "minRequestIntervalSeconds",
            "maxAttempts",
            "maxRetryDelaySeconds",
        },
        "personal feed policies.bilingualPresentation",
    )
    _limit(presentation["maxRequestsPerRun"], "personal feed policies.bilingualPresentation.maxRequestsPerRun", 1, 50)
    _limit(presentation["maxInputChars"], "personal feed policies.bilingualPresentation.maxInputChars", 100, 12_000)
    _limit(presentation["shortHeadlineMaxChars"], "personal feed policies.bilingualPresentation.shortHeadlineMaxChars", 10, 240)
    _limit(presentation["summaryMaxChars"], "personal feed policies.bilingualPresentation.summaryMaxChars", 40, 1600)
    _limit(presentation["minRequestIntervalSeconds"], "personal feed policies.bilingualPresentation.minRequestIntervalSeconds", 1, 120)
    _limit(presentation["maxAttempts"], "personal feed policies.bilingualPresentation.maxAttempts", 1, 5)
    _limit(presentation["maxRetryDelaySeconds"], "personal feed policies.bilingualPresentation.maxRetryDelaySeconds", 1, 120)
    if not isinstance(config["sources"], list) or not config["sources"]:
        raise ContractError("personal feed sources must be a non-empty array")
    ids: set[str] = set()
    for index, value in enumerate(config["sources"]):
        label = f"personal feed sources[{index}]"
        expected_keys = {"id", "name", "classification", "sourceUrl", "fetchUrl", "parser", "expectedContentTypes", "contentLanguage", "platforms", "platformIds", "transport", "relevanceRevision", "match"}
        if isinstance(value, dict) and "failurePolicy" in value:
            expected_keys.add("failurePolicy")
        if isinstance(value, dict):
            expected_keys.update(value.keys() & {"fetchEnabled", "publishEnabled"})
        source = _expect_keys(value, expected_keys, label)
        source_id = _expect_identifier(source["id"], f"{label}.id")
        if source_id in ids:
            raise ContractError(f"duplicate personal feed source id: {source_id}")
        ids.add(source_id)
        if not isinstance(source.get("fetchEnabled", True), bool):
            raise ContractError(f"{label}.fetchEnabled must be a boolean")
        if not isinstance(source.get("publishEnabled", True), bool):
            raise ContractError(f"{label}.publishEnabled must be a boolean")
        _text(source["name"], f"{label}.name")
        _expect_identifier(source["relevanceRevision"], f"{label}.relevanceRevision")
        if source["classification"] not in {"official", "unofficial"}:
            raise ContractError(f"{label}.classification must be official or unofficial")
        parser = source["parser"]
        if parser not in PARSER_TYPES:
            raise ContractError(f"{label}.parser is unsupported")
        if source.get("failurePolicy", "required") not in {"required", "isolate"}:
            raise ContractError(f"{label}.failurePolicy is unsupported")
        if source.get("failurePolicy") == "isolate" and source["classification"] != "unofficial":
            raise ContractError(f"{label}.failurePolicy=isolate requires an unofficial source")
        if source["expectedContentTypes"] != CONTENT_TYPES[parser]:
            raise ContractError(f"{label}.expectedContentTypes must match parser")
        fetch_url = _expect_https_url(source["fetchUrl"], f"{label}.fetchUrl")
        _expect_https_url(source["sourceUrl"], f"{label}.sourceUrl")
        parsed = urlsplit(fetch_url)
        if parsed.username or parsed.password or parsed.port not in {None, 443}:
            raise ContractError(f"{label}.fetchUrl must use credential-free standard HTTPS")
        _validate_platforms(source["platforms"], f"{label}.platforms")
        if source["contentLanguage"] != "en":
            raise ContractError(f"{label}.contentLanguage must be en")
        _validate_platform_ids(source["platformIds"], f"{label}.platformIds")
        _validate_transport(source, label, fetch_url)
        _validate_match(source["match"], parser, f"{label}.match")
    if not isinstance(config["discoveredSources"], list) or not config["discoveredSources"]:
        raise ContractError("personal feed discoveredSources must be a non-empty array")
    direct_ids = set(ids)
    for index, value in enumerate(config["discoveredSources"]):
        label = f"personal feed discoveredSources[{index}]"
        source = _expect_keys(
            value,
            {"id", "name", "classification", "sourceUrl", "parser", "expectedContentTypes", "contentLanguage", "platforms", "platformIds", "transport", "relevanceRevision", "discovery"},
            label,
        )
        source_id = _expect_identifier(source["id"], f"{label}.id")
        if source_id in ids:
            raise ContractError(f"duplicate personal feed source id: {source_id}")
        ids.add(source_id)
        _text(source["name"], f"{label}.name")
        _expect_identifier(source["relevanceRevision"], f"{label}.relevanceRevision")
        if source["classification"] != "official":
            raise ContractError(f"{label}.classification must be official")
        if source["parser"] not in {"meta_business_news_html", "meta_business_help_html", "meta_developer_blog_html", "meta_engineering_html"}:
            raise ContractError(f"{label}.parser is unsupported")
        if (source["parser"] == "meta_engineering_html") != (source_id == ENGINEERING_SOURCE_ID):
            raise ContractError(f"{label}.Engineering parser and source ID must match")
        if source["expectedContentTypes"] != CONTENT_TYPES[source["parser"]]:
            raise ContractError(f"{label}.expectedContentTypes must match parser")
        source_url = _expect_https_url(source["sourceUrl"], f"{label}.sourceUrl")
        _validate_platforms(source["platforms"], f"{label}.platforms")
        if source["contentLanguage"] != "en":
            raise ContractError(f"{label}.contentLanguage must be en")
        _validate_platform_ids(source["platformIds"], f"{label}.platformIds")
        transport = _validate_transport(source, label)
        if urlsplit(source_url).hostname not in transport["allowedContentHosts"]:
            raise ContractError(f"{label}.sourceUrl host must be allowed")
        discovery_fields = {"fromSourceIds", "allowedPathPrefix"}
        if source_id != ENGINEERING_SOURCE_ID:
            discovery_fields.add("maxLinksPerSourceItem")
        discovery = _expect_keys(
            source["discovery"],
            discovery_fields,
            f"{label}.discovery",
        )
        origin_ids = discovery["fromSourceIds"]
        if not isinstance(origin_ids, list) or not origin_ids:
            raise ContractError(f"{label}.discovery.fromSourceIds must be a non-empty array")
        if len(origin_ids) != len(set(origin_ids)):
            raise ContractError(f"{label}.discovery.fromSourceIds must not contain duplicates")
        for origin_id in origin_ids:
            _expect_identifier(origin_id, f"{label}.discovery.fromSourceIds[]")
            if origin_id not in direct_ids:
                raise ContractError(f"{label}.discovery.fromSourceIds must reference direct sources")
            origin = next(item for item in config["sources"] if item["id"] == origin_id)
            if origin["parser"] != "rss" or origin["classification"] != "unofficial":
                raise ContractError(f"{label}.discovery.fromSourceIds must reference unofficial RSS sources")
        expected_host, expected_prefix = {
            "meta_business_news_html": ("www.facebook.com", "/business/news/"),
            "meta_business_help_html": ("www.facebook.com", "/business/help/"),
            "meta_developer_blog_html": ("developers.facebook.com", "/blog/post/"),
            "meta_engineering_html": ("engineering.fb.com", "/"),
        }[source["parser"]]
        if source["transport"]["allowedFetchHosts"] != [expected_host] or source["transport"]["allowedContentHosts"] != [expected_host]:
            raise ContractError(f"{label}.transport must be restricted to its official host")
        if discovery["allowedPathPrefix"] != expected_prefix:
            raise ContractError(f"{label}.discovery.allowedPathPrefix is unsupported")
        if source_id == ENGINEERING_SOURCE_ID and (
            transport["maxRedirects"] != 0
            or transport["maxResponseBytes"] > MAX_ARTICLE_PAGE_BYTES
        ):
            raise ContractError(f"{label}.Engineering transport exceeds its safety limits")
        if "maxLinksPerSourceItem" in discovery_fields:
            _limit(discovery["maxLinksPerSourceItem"], f"{label}.discovery.maxLinksPerSourceItem", 1, 25)
    return config


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    try:
        return validate_config(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError as error:
        raise ContractError(f"missing personal feed config: {path}") from error
    except json.JSONDecodeError as error:
        raise ContractError(f"invalid personal feed config JSON: {path}") from error


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _strip_html(value: str) -> str:
    return _normalise(re.sub(r"<[^>]+>", " ", value or ""))


def _rss_presentation_text(value: str) -> str:
    """Keep RSS block and sentence boundaries for transient model input only."""
    decoded = html.unescape(value or "")
    marked = RSS_BLOCK_TAG.sub("\n", RSS_NONCONTENT_TAG.sub(" ", decoded))
    text = RSS_TAG.sub(" ", marked)
    return "\n\n".join(_normalise(paragraph) for paragraph in text.splitlines() if _normalise(paragraph))


def _shorten_rss_presentation_context(value: str, maximum: int) -> str:
    """Fit complete RSS paragraphs or sentences within ``maximum`` characters.

    The input is never persisted.  The function deliberately never cuts a
    sentence mid-way: if the leading semantic unit cannot fit, the title alone
    remains available to the presentation request.
    """
    if len(value) <= maximum:
        return value
    selected: list[str] = []
    for paragraph in value.split("\n\n"):
        units = [unit.strip() for unit in SENTENCE_BOUNDARY.split(paragraph) if unit.strip()]
        for unit in units:
            candidate = "\n\n".join([*selected, unit])
            if len(candidate) > maximum:
                return "\n\n".join(selected)
            selected.append(unit)
    return "\n\n".join(selected)


def _presentation_context_for_model(raw: dict[str, Any], policy: dict[str, Any]) -> str:
    context = raw.get("presentationContext", raw["sourceContext"])
    if raw.get("presentationContextKind") == "rss":
        return _shorten_rss_presentation_context(context, policy["maxInputChars"])
    return context[: policy["maxInputChars"]]


def _canonical_url(value: str) -> str:
    parsed = urlsplit(value)
    pairs = [(key, item) for key, item in parse_qsl(parsed.query, keep_blank_values=True) if not key.lower().startswith("utm_") and key.lower() not in TRACKING_QUERY_KEYS]
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", urlencode(pairs), ""))


def validate_manual_exclusions(payload: Any, config: dict[str, Any]) -> frozenset[str]:
    manifest = _expect_keys(payload, {"schemaVersion", "entries"}, "personal feed manual exclusions")
    if manifest["schemaVersion"] != MANUAL_EXCLUSIONS_SCHEMA_VERSION:
        raise ContractError("personal feed manual exclusions schemaVersion is unsupported")
    entries = manifest["entries"]
    if not isinstance(entries, list) or len(entries) > 500:
        raise ContractError("personal feed manual exclusions.entries must be an array of at most 500")
    allowed_hosts = {
        host
        for source in _all_sources(config)
        for host in source["transport"]["allowedContentHosts"]
    }
    urls: set[str] = set()
    for index, value in enumerate(entries):
        label = f"personal feed manual exclusions.entries[{index}]"
        entry = _expect_keys(value, {"url", "reason"}, label)
        url = _expect_https_url(entry["url"], f"{label}.url")
        parsed = urlsplit(url)
        if parsed.username or parsed.password or parsed.port not in {None, 443}:
            raise ContractError(f"{label}.url must use credential-free standard HTTPS")
        if parsed.hostname not in allowed_hosts or _canonical_url(url) != url:
            raise ContractError(f"{label}.url must be a canonical configured content URL")
        _expect_identifier(entry["reason"], f"{label}.reason")
        if url in urls:
            raise ContractError(f"{label}.url duplicates another manual exclusion")
        urls.add(url)
    return frozenset(urls)


def load_manual_exclusions(path: Path, config: dict[str, Any]) -> frozenset[str]:
    try:
        return validate_manual_exclusions(json.loads(path.read_text(encoding="utf-8")), config)
    except FileNotFoundError as error:
        raise ContractError(f"missing personal feed manual exclusions: {path}") from error
    except json.JSONDecodeError as error:
        raise ContractError(f"invalid personal feed manual exclusions JSON: {path}") from error


class _LinkExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() != "a":
            return
        href = next((value for name, value in attrs if name.casefold() == "href"), None)
        if href:
            self.links.append(html.unescape(href).strip())


class _ArticleLinkExtractor(_LinkExtractor):
    """Accept in-text links, not page navigation or related-story cards."""

    def __init__(self) -> None:
        super().__init__()
        self.article_depth = 0
        self.paragraph_depth = 0
        self.article_seen = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() == "article":
            if self.article_depth:
                self.article_depth += 1
            elif not self.article_seen:
                self.article_seen = True
                self.article_depth = 1
        if tag.casefold() == "p" and self.article_depth:
            self.paragraph_depth += 1
        if self.article_depth and self.paragraph_depth:
            super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag.casefold() == "p" and self.paragraph_depth:
            self.paragraph_depth -= 1
        if tag.casefold() == "article" and self.article_depth:
            self.article_depth -= 1
            if not self.article_depth:
                self.paragraph_depth = 0


class _AdsUploaderBlogParser(HTMLParser):
    """Read visible article cards from the public blog index, never script data."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cards: list[dict[str, str]] = []
        self.current: dict[str, str] | None = None
        self.capture: str | None = None
        self.card_count = 0
        self.skip_content = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self.skip_content = True
        if self.skip_content:
            return
        values = {key: value for key, value in attrs if value is not None}
        if tag == "article":
            self.card_count += 1
            self.current = {}
            return
        if self.current is None:
            return
        if tag == "a" and re.fullmatch(r"/blog/[a-z0-9-]+", values.get("href", "")):
            self.current["path"] = values["href"]
        elif tag == "h2" and "path" in self.current:
            self.capture = "title"
            self.current["title"] = ""
        elif tag == "p":
            self.capture = "description"
            self.current["description"] = ""
        elif tag == "time":
            self.current["date"] = values.get("datetime", "")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self.skip_content = False
        if tag in {"h2", "p"}:
            self.capture = None
        if tag == "article" and self.current is not None:
            self.cards.append(self.current)
            self.current = None

    def handle_data(self, data: str) -> None:
        if self.current is not None and self.capture and not self.skip_content:
            self.current[self.capture] += data


class _MetaBusinessNewsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.metadata: dict[str, str] = {}
        self.text: list[str] = []
        self.article_text: list[str] = []
        self.canonical_link = ""
        self.headings: list[str] = []
        self._in_h1 = False
        self._skip_depth = 0
        self._content_depth = 0
        self._fb4b_main_depth = 0
        self._fb4b_in_date_heading = False
        self._fb4b_in_first_heading = False
        self._fb4b_seen_heading = False
        self.fb4b_date_heading: list[str] = []
        self.fb4b_title: list[str] = []
        self.html_title: list[str] = []
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized = tag.casefold()
        if normalized in {"script", "style", "noscript"}:
            self._skip_depth += 1
            return
        if not self._skip_depth:
            if normalized == "div":
                values = {name.casefold(): value for name, value in attrs if value is not None}
                if self._fb4b_main_depth:
                    self._fb4b_main_depth += 1
                elif values.get("id") == "FB4BResponsiveMainContent" and values.get("role", "").casefold() == "main":
                    self._fb4b_main_depth = 1
            if self._fb4b_main_depth and not self._fb4b_seen_heading:
                if normalized == "h6":
                    self._fb4b_in_date_heading = True
                elif normalized == "h1":
                    self._fb4b_seen_heading = True
                    self._fb4b_in_first_heading = True
        if normalized in {"main", "article"} and not self._skip_depth:
            self._content_depth += 1
        if normalized == "h1":
            self._in_h1 = True
        if normalized == "title":
            self._in_title = True
        if normalized == "link":
            values = {name.casefold(): value for name, value in attrs if value is not None}
            if "canonical" in values.get("rel", "").casefold().split() and values.get("href"):
                self.canonical_link = values["href"]
        if normalized != "meta":
            return
        values = {name.casefold(): value for name, value in attrs if value is not None}
        key = (values.get("property") or values.get("name") or "").casefold()
        content = values.get("content")
        if key and content:
            self.metadata.setdefault(key, _normalise(content))

    def handle_endtag(self, tag: str) -> None:
        if not self._skip_depth and self._fb4b_main_depth:
            if tag.casefold() == "h6":
                self._fb4b_in_date_heading = False
            elif tag.casefold() == "h1":
                self._fb4b_in_first_heading = False
            elif tag.casefold() == "div":
                self._fb4b_main_depth -= 1
        if tag.casefold() in {"main", "article"} and not self._skip_depth and self._content_depth:
            self._content_depth -= 1
        if tag.casefold() == "h1":
            self._in_h1 = False
        if tag.casefold() == "title":
            self._in_title = False
        if tag.casefold() in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip_depth and data.strip():
            self.text.append(data)
            if self._content_depth:
                self.article_text.append(data)
            if self._fb4b_main_depth and self._fb4b_in_date_heading and not self._fb4b_seen_heading:
                self.fb4b_date_heading.append(data)
            if self._fb4b_in_first_heading:
                self.fb4b_title.append(data)
            if self._in_h1:
                self.headings.append(data)
            if self._in_title:
                self.html_title.append(data)


def _canonical_official_news_url(value: str, source: dict[str, Any]) -> str | None:
    parsed_input = urlsplit(value)
    # `_sp` is a known Meta link decoration.  It is stripped only for this
    # official-link discovery path; article identity URLs keep the existing
    # conservative query handling.
    input_pairs = [
        (key, item)
        for key, item in parse_qsl(parsed_input.query, keep_blank_values=True)
        if key.casefold() != "_sp"
    ]
    discovery_input = urlunsplit(
        (parsed_input.scheme, parsed_input.netloc, parsed_input.path, urlencode(input_pairs), parsed_input.fragment)
    )
    canonical = _canonical_url(discovery_input)
    parsed = urlsplit(canonical)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    if port not in {None, 443} or parsed.hostname not in source["transport"]["allowedFetchHosts"] or parsed.query:
        return None
    prefix = source["discovery"]["allowedPathPrefix"]
    if not parsed.path.startswith(prefix):
        return None
    slug = parsed.path[len(prefix):].strip("/")
    if source["parser"] == "meta_business_help_html":
        if not re.fullmatch(r"[0-9]+", slug):
            return None
        return urlunsplit(("https", parsed.netloc.lower(), f"{prefix}{slug}", "", ""))
    if source["parser"] == "meta_developer_blog_html":
        if not re.fullmatch(r"20\d{2}/(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/[A-Za-z0-9][A-Za-z0-9_-]*", slug):
            return None
        return urlunsplit(("https", parsed.netloc.lower(), f"{prefix}{slug}/", "", ""))
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", slug):
        return None
    return urlunsplit(("https", parsed.netloc.lower(), f"{prefix}{slug}", "", ""))


def _official_news_links(markup: str, source: dict[str, Any], *, article_only: bool = False) -> tuple[list[str], int]:
    # Engineering is sourced exclusively from scoped article HTML, not RSS.
    if source["id"] == ENGINEERING_SOURCE_ID:
        return [], 0
    parser = _ArticleLinkExtractor() if article_only else _LinkExtractor()
    parser.feed(markup)
    links: list[str] = []
    seen: set[str] = set()
    for href in parser.links:
        candidate = _canonical_official_news_url(href, source)
        if candidate is None or candidate in seen:
            continue
        seen.add(candidate)
        links.append(candidate)
    maximum = source["discovery"]["maxLinksPerSourceItem"]
    return links[:maximum], max(0, len(links) - maximum)


def _canonical_official_reference_url(value: str) -> str | None:
    """Allow only known Meta document URL shapes, never arbitrary same-domain links.

    This validates URL ownership and shape, not the document's content or date.
    News eligibility is decided separately.
    """
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if parsed.scheme != "https" or parsed.username or parsed.password:
        return None
    try:
        if parsed.port not in {None, 443}:
            return None
    except ValueError:
        return None
    if any(
        key.casefold() != "_sp" and not key.casefold().startswith("utm_") and key.casefold() not in TRACKING_QUERY_KEYS
        for key, _ in parse_qsl(parsed.query, keep_blank_values=True)
    ):
        return None
    host = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/")
    if host == "www.facebook.com" and re.fullmatch(r"/business/help/[0-9]+", path):
        return f"https://{host}{path}/"
    if host == "www.facebook.com" and re.fullmatch(r"/business/news/[A-Za-z0-9][A-Za-z0-9_-]*", path):
        return f"https://{host}{path}"
    if host == "developers.facebook.com" and re.fullmatch(r"/blog/post/20\d{2}/(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/[A-Za-z0-9][A-Za-z0-9_-]*", path):
        return f"https://{host}{path}/"
    return None


def _article_official_references(markup: str) -> list[str]:
    parser = _ArticleLinkExtractor()
    parser.feed(markup)
    return list(dict.fromkeys(
        candidate for href in parser.links
        if (candidate := _canonical_official_reference_url(href)) is not None
    ))[:10]


def _engineering_ref(value: str) -> str | None:
    try:
        return canonical_engineering_article_url(value)
    except EngineeringArticleError:
        return None


def _validate_official_references(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > 10 or not all(isinstance(url, str) for url in value) or len(value) != len(set(value)):
        raise ContractError(f"{label} must contain at most ten unique URLs")
    for url in value:
        if _canonical_official_reference_url(url) == url:
            continue
        try:
            if canonical_engineering_article_url(url) == url:
                continue
        except EngineeringArticleError:
            pass
        raise ContractError(f"{label} contains an unsupported official reference URL")
    return value


def _meta_business_news_date(text: str, metadata: dict[str, str] | None = None, *, allow_missing: bool = False) -> str | None:
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    matches = re.findall(
        rf"\[?(?:Announcements?|Best Practices?|Insights|News|Updates?)\]?\s*(?:·\s*)?\[?((?:{months})\s+\d{{1,2}},\s+\d{{4}})\]?",
        text,
        flags=re.IGNORECASE,
    )
    dates: set[str] = set()
    try:
        for value in matches:
            dates.add(datetime.strptime(value.title(), "%B %d, %Y").date().isoformat())
        published = (metadata or {}).get("article:published_time")
        if published:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))?", published):
                raise ValueError("invalid published time")
            dates.add(datetime.fromisoformat(published.replace("Z", "+00:00")).date().isoformat())
    except ValueError as error:
        raise ContractError("Meta for Business News article has an invalid publication date") from error
    if not dates and allow_missing:
        return None
    if len(dates) != 1:
        raise ContractError("Meta for Business News article has missing or conflicting publication dates")
    return dates.pop()


def _meta_business_news_item(source: dict[str, Any], url: str, body: str, origin_ids: list[str]) -> dict[str, Any]:
    parser = _MetaBusinessNewsParser()
    parser.feed(body)
    canonical = _canonical_official_news_url(parser.metadata.get("og:url", ""), source)
    if canonical != url or parser.metadata.get("og:type", "").casefold() != "article":
        raise ContractError("Meta for Business News article metadata does not match its discovered URL")
    full_title = _text(parser.metadata.get("og:title"), "Meta for Business News article title")
    title = full_title[:280]
    description = _text(parser.metadata.get("og:description"), "Meta for Business News article description")[:3500]
    date_text = list(parser.article_text)
    if _normalise(" ".join(parser.fb4b_title)).casefold() == _normalise(full_title).casefold():
        date_text.extend(parser.fb4b_date_heading)
    published = _meta_business_news_date(_normalise(" ".join(date_text)), parser.metadata, allow_missing=True)
    return {
        "key": url,
        "url": url,
        "title": title,
        "publishedDate": published,
        "updatedDate": None,
        "matchEvidence": [f"discovered-via:{origin_id}" for origin_id in origin_ids],
        "sourceContext": description,
        "presentationContext": description,
        "presentationContextKind": "plain",
        "fingerprint": _fingerprint(url, title, published or "", description),
    }


def _meta_business_help_item(source: dict[str, Any], url: str, body: str, origin_ids: list[str]) -> dict[str, Any]:
    parser = _MetaBusinessNewsParser()
    parser.feed(body)
    canonical = _canonical_official_news_url(parser.canonical_link, source)
    og_url = _canonical_official_news_url(parser.metadata.get("og:url", ""), source)
    if canonical != url or og_url != url or parser.metadata.get("og:type", "").casefold() != "website":
        raise ContractError("Meta Business Help metadata does not match its discovered URL")
    raw_title = _normalise(" ".join(parser.html_title))
    title = raw_title.split(" | ", 1)[0].strip()
    suffix = raw_title.split(" | ", 1)[1].casefold() if " | " in raw_title else ""
    if not title or not any(brand in suffix for brand in ("meta", "facebook")) or title.casefold() in {"facebook", "meta", "log in", "login"}:
        raise ContractError("Meta Business Help has no specific document title")
    title = title[:280]
    description = _text(parser.metadata.get("og:description"), "Meta Business Help description")[:3500]
    return {
        "key": url, "url": url, "title": title, "publishedDate": None, "updatedDate": None,
        "matchEvidence": [f"discovered-via:{origin_id}" for origin_id in origin_ids],
        "sourceContext": description, "presentationContext": description, "presentationContextKind": "plain",
        "fingerprint": _fingerprint(url, title, "", description),
    }


def _meta_developer_blog_item(source: dict[str, Any], url: str, body: str, origin_ids: list[str]) -> dict[str, Any]:
    parser = _MetaBusinessNewsParser()
    parser.feed(body)
    if (
        _canonical_official_news_url(parser.metadata.get("og:url", ""), source) != url
        or _canonical_official_news_url(parser.canonical_link, source) != url
    ):
        raise ContractError("Meta Developer Blog canonical metadata does not match its discovered URL")
    title = _text(parser.metadata.get("og:title"), "Meta Developer Blog title")[:280]
    _text(_normalise(" ".join(parser.headings)), "Meta Developer Blog visible headline")
    description = _text(parser.metadata.get("og:description"), "Meta Developer Blog description")[:3500]
    visible = _normalise(" ".join(parser.text))
    date_match = re.search(r"(20\d{2})年(\d{1,2})月(\d{1,2})日", visible)
    if date_match:
        year, month, day = map(int, date_match.groups())
        try:
            published = datetime(year, month, day).date().isoformat()
        except ValueError as error:
            raise ContractError("Meta Developer Blog has an invalid visible date") from error
    else:
        months = "January|February|March|April|May|June|July|August|September|October|November|December"
        date_match = re.search(rf"\b({months})\s+\d{{1,2}},\s+20\d{{2}}\b", visible, flags=re.IGNORECASE)
        if date_match is None:
            raise ContractError("Meta Developer Blog is missing a visible date")
        try:
            published = datetime.strptime(date_match.group(0), "%B %d, %Y").date().isoformat()
        except ValueError as error:
            raise ContractError("Meta Developer Blog has an invalid visible date") from error
    path_date = re.match(r"/blog/post/(20\d{2})/(\d{1,2})/(\d{1,2})/", urlsplit(url).path)
    try:
        url_date = datetime(*map(int, path_date.groups())).date().isoformat() if path_date else None
    except ValueError as error:
        raise ContractError("Meta Developer Blog has an invalid URL date") from error
    if published != url_date:
        raise ContractError("Meta Developer Blog visible date does not match article URL")
    return {
        "key": url,
        "url": url,
        "title": title,
        "publishedDate": published,
        "updatedDate": None,
        "matchEvidence": [f"discovered-via:{origin_id}" for origin_id in origin_ids],
        "sourceContext": description,
        "presentationContext": description,
        "presentationContextKind": "plain",
        "fingerprint": _fingerprint(url, title, published, description),
    }


def _fingerprint(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def _date_from_feed(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return email.utils.parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, OverflowError):
        return _date(value, "source date", nullable=True) if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", value) else None


def _contains_term(text: str, term: str) -> bool:
    normalized = term.casefold()
    if re.fullmatch(r"[a-z0-9+ ]+", normalized):
        return re.search(rf"(?<![a-z0-9]){re.escape(normalized)}(?![a-z0-9])", text) is not None
    return normalized in text


def _first_matching_term(text: str, terms: tuple[str, ...]) -> str | None:
    return next((term for term in terms if _contains_term(text, term)), None)


def _classify_publication(source: dict[str, Any], raw: dict[str, Any]) -> tuple[str, list[str]]:
    """Decide whether a retained candidate is included, without public ranking.

    ``drop`` is an internal exclusion state.  It preserves a candidate for a
    future source-rule revision, but never publishes it or schedules a model
    request.  All included items are displayed by source and recency only.
    """
    source_id = source["id"]
    title = str(raw.get("title") or "").casefold()
    context = str(raw.get("sourceContext") or "").casefold()
    categories = "\n".join(str(value) for value in raw.get("categories", [])).casefold()
    searchable = "\n".join((title, context, categories))
    relevance = _first_matching_term(searchable, RELEVANCE_TERMS)
    drop = _first_matching_term(searchable, DROP_TERMS)

    if source_id == "meta-business-sdk-releases":
        return PUBLICATION_INCLUDED, ["source:business-sdk-release"]
    if source_id == "meta-business-news-discovered":
        return PUBLICATION_INCLUDED, ["source:meta-business-news"]
    if source_id == "meta-developer-blog-discovered":
        return PUBLICATION_INCLUDED, ["source:meta-developer-blog"]
    if source_id == "meta-product-news-rss":
        if relevance is not None:
            return PUBLICATION_INCLUDED, [f"relevance:{relevance}"]
        if drop is not None:
            return "drop", [f"non_ads:{drop}"]
        return "drop", ["non_ads:product-news"]
    if source_id == "jon-loomer-meta-ads":
        competitor = _first_matching_term(title, COMPETITOR_ONLY_TERMS)
        if competitor is not None:
            return "drop", [f"competitor:{competitor}"]
        return PUBLICATION_INCLUDED, ["source:meta-advertising-context"]
    if source_id == "social-media-today-meta-ads":
        if drop is not None:
            return "drop", [f"non_ads:{drop}"]
        return PUBLICATION_INCLUDED, ["source:meta-ads-context"]
    return PUBLICATION_INCLUDED, ["source:configured-source"]


def _write_jev_routing_stats(destination: dict[str, Any] | None, value: dict[str, Any]) -> None:
    if destination is not None:
        destination.clear()
        destination.update(value)


def _jev_publication_from_environment(
    timeout: float,
    stats: dict[str, Any] | None,
) -> Callable[[dict[str, Any], dict[str, Any]], tuple[str, list[str]]] | None:
    """Return the explicit Jev routing classifier, or the safe legacy fallback.

    The model receives only transient title/context data after source, parser,
    freshness and static eligibility checks.  Provider output and input prose are
    never retained in state, logs, or the routing artifact.
    """
    setting = os.environ.get("META_ADS_JEV_ROUTING_ENABLED", "").strip().lower() or "false"
    if setting not in {"true", "false"}:
        raise ContractError("META_ADS_JEV_ROUTING_ENABLED must be true, false, or unset")
    report: dict[str, Any] = {
        "schemaVersion": "meta-ads-jev-routing/v1",
        "runStatus": "started",
        "enabled": setting == "true",
        "routingEffect": setting == "true",
        "requestedModelId": JEV_REQUESTED_MODEL_ID,
        "questionSetVersion": JEV_QUESTION_SET_VERSION,
        "rawProviderResponseStored": False,
        "credentialStored": False,
        "results": [],
    }
    _write_jev_routing_stats(stats, report)
    if setting == "false":
        report["summary"] = {"classified": 0, "choices": {}, "errors": 0}
        return None
    api_key = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if not api_key:
        report["failureCode"] = "missing_api_key"
        raise ContractError("TYPESAFE_API_KEY is required when META_ADS_JEV_ROUTING_ENABLED=true")

    def classify(source: dict[str, Any], raw: dict[str, Any]) -> tuple[str, list[str]]:
        item_id = f"{source['id']}-{raw['fingerprint'][:20]}"
        started = time.monotonic()
        request_item = {
            "itemId": item_id,
            "sourceId": source["id"],
            "title": raw["title"],
            "sourceContext": str(raw.get("sourceContext") or ""),
        }
        try:
            response = post_jev_request(build_jev_request(request_item), api_key, timeout)
            answer, provider_model_id = extract_jev_answer(response)
        except JevRequestError as error:
            report["results"].append({"itemId": item_id, "sourceId": source["id"], "outcome": "error", "errorCode": error.code})
            report["failureCode"] = error.code
            raise ContractError(f"Jev relevance routing failed: {error.code}") from error
        except Exception as error:
            report["results"].append({"itemId": item_id, "sourceId": source["id"], "outcome": "error", "errorCode": "transport_error"})
            report["failureCode"] = "transport_error"
            raise ContractError("Jev relevance routing failed: transport_error") from error
        choice = answer.get("choice") if isinstance(answer, dict) else None
        if choice not in JEV_RELEVANCE_CHOICES:
            report["failureCode"] = "invalid_choice"
            raise ContractError("Jev relevance routing returned an unsupported choice")
        report["results"].append({
            "itemId": item_id,
            "sourceId": source["id"],
            "outcome": "classified",
            "choice": choice,
            "confidence": answer.get("confidence"),
            "providerModelId": provider_model_id,
            "latencyMs": round((time.monotonic() - started) * 1000),
        })
        return JEV_PUBLICATION_STATUS[choice], [f"jev:{choice}"]

    return classify


def _finalize_jev_routing_stats(
    stats: dict[str, Any] | None,
    now: str,
    *,
    run_status: str,
    failure_code: str | None = None,
) -> None:
    if stats is None or not stats:
        return
    results = stats.get("results", [])
    choices: dict[str, int] = {}
    for result in results:
        if result.get("outcome") == "classified":
            choice = result["choice"]
            choices[choice] = choices.get(choice, 0) + 1
    stats["generatedAt"] = now
    stats["runStatus"] = run_status
    if failure_code:
        stats["failureCode"] = failure_code
    else:
        stats.pop("failureCode", None)
    stats["summary"] = {"classified": sum(choices.values()), "choices": dict(sorted(choices.items())), "errors": sum(result.get("outcome") == "error" for result in results)}


def _match(
    source: dict[str, Any],
    title: str,
    source_context: str,
    categories: list[str],
) -> tuple[list[str] | None, list[bool]]:
    policy = source["match"]
    if policy["kind"] == "all":
        return [], []
    if policy["kind"] == "any_terms":
        searchable = "\n".join([title, source_context, *categories]).casefold()
        matched = next((term for term in policy["terms"] if _contains_term(searchable, term)), None)
        return ([f"keyword:{matched}"] if matched else None), []
    if policy["kind"] == "rss_category":
        category_set = {item.casefold() for item in categories}
        matched = [item for item in policy["categories"] if item.casefold() in category_set]
        return ([f"category:{item}" for item in matched] or None), []
    if policy["kind"] == "rss_category_and_terms":
        category_set = {item.casefold() for item in categories}
        matched_categories = [item for item in policy["categories"] if item.casefold() in category_set]
        if not matched_categories:
            return None, []
        searchable = "\n".join([title, source_context]).casefold()
        matched_term = next((term for term in policy["terms"] if _contains_term(searchable, term)), None)
        if matched_term is None:
            return None, []
        return (
            [f"category:{item}" for item in matched_categories] + [f"keyword:{matched_term}"],
            [],
        )
    # Each group has an explicit search scope. Legacy all_groups configurations
    # remain title-only; a source may opt in to title_and_context for only the
    # groups where RSS descriptions add meaningful relevance evidence.
    scopes = policy.get("groupSearchFields", ["title"] * len(policy["groups"]))
    title_text = title.casefold()
    title_and_context = "\n".join([title, source_context]).casefold()
    search_texts = [title_text if scope == "title" else title_and_context for scope in scopes]
    terms = [
        next((candidate for candidate in group if _contains_term(search_text, candidate)), None)
        for group, search_text in zip(policy["groups"], search_texts)
    ]
    group_matches = [term is not None for term in terms]
    if not all(group_matches):
        return None, group_matches
    evidence: list[str] = []
    for term in terms:
        assert term is not None
        evidence.append(f"keyword:{term}")
    return evidence, group_matches


def _rss_items(
    source: dict[str, Any],
    body: str,
    pipeline: dict[str, Any] | None = None,
    discovery_source: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    try:
        root = SafeElementTree.fromstring(body)
    except (DefusedXmlException, StandardElementTree.ParseError) as error:
        raise ContractError(f"personal feed source {source['id']} returned invalid or unsafe RSS") from error
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] != "item":
            continue
        if pipeline is not None:
            pipeline["parsedItems"] += 1
        fields: dict[str, list[str]] = {}
        for child in node:
            name = child.tag.rsplit("}", 1)[-1]
            fields.setdefault(name, []).append(_normalise("".join(child.itertext())))
        title = _strip_html((fields.get("title") or [""])[0])
        url = _canonical_url((fields.get("link") or [""])[0])
        parsed = urlsplit(url)
        if not title or parsed.scheme != "https" or parsed.hostname not in source["transport"]["allowedContentHosts"] or url in seen:
            continue
        if pipeline is not None:
            pipeline["validItems"] += 1
        seen.add(url)
        published = _date_from_feed((fields.get("pubDate") or fields.get("published") or [None])[0])
        updated = _date_from_feed((fields.get("updated") or [None])[0])
        source_context_markup = (fields.get("encoded") or fields.get("description") or fields.get("content") or [""])[0]
        source_context = _strip_html(source_context_markup)
        items.append({
            "key": url,
            "url": url,
            "title": title[:280],
            "publishedDate": published,
            "updatedDate": updated,
            "matchEvidence": [],
            # This value is used only during this run.  It is deliberately not persisted.
            "sourceContext": source_context,
            "presentationContext": _rss_presentation_text(source_context_markup),
            "presentationContextKind": "rss",
            "categories": [item for item in fields.get("category", []) if item],
            "sourceContextMarkup": source_context_markup if discovery_source else "",
            "fingerprint": _fingerprint(url, title, published or "", updated or "", source_context),
        })
        if len(items) > source["transport"]["maxItems"]:
            raise ContractError(f"personal feed source {source['id']} exceeds its item limit")
    return items


def _github_release_items(source: dict[str, Any], body: str, pipeline: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as error:
        raise ContractError(f"personal feed source {source['id']} returned invalid JSON") from error
    if not isinstance(payload, list):
        raise ContractError(f"personal feed source {source['id']} release payload must be an array")
    items: list[dict[str, Any]] = []
    for release in payload:
        if pipeline is not None:
            pipeline["parsedItems"] += 1
        if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
            continue
        tag = _strip_html(str(release.get("name") or release.get("tag_name") or ""))
        url = _canonical_url(str(release.get("html_url") or ""))
        parsed = urlsplit(url)
        if not tag or parsed.scheme != "https" or parsed.hostname not in source["transport"]["allowedContentHosts"]:
            continue
        if pipeline is not None:
            pipeline["validItems"] += 1
        published = _date_from_feed(str(release.get("published_at") or release.get("created_at") or ""))
        updated = _date_from_feed(str(release.get("updated_at") or ""))
        source_context = _normalise(str(release.get("body") or ""))
        items.append({
            "key": str(release.get("tag_name") or url),
            "url": url,
            "title": tag[:280],
            "publishedDate": published,
            "updatedDate": updated,
            "matchEvidence": [],
            # Release notes are used only as model input and are never stored in state or feed JSON.
            "sourceContext": source_context,
            "presentationContext": source_context,
            "presentationContextKind": "plain",
            "categories": [],
            "fingerprint": _fingerprint(str(release.get("tag_name") or url), tag, published or "", updated or "", source_context),
        })
        if len(items) > source["transport"]["maxItems"]:
            raise ContractError(f"personal feed source {source['id']} exceeds its item limit")
    return items


def _adsuploader_blog_items(source: dict[str, Any], body: str, pipeline: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    parser = _AdsUploaderBlogParser()
    parser.feed(body)
    if not parser.cards or len(parser.cards) != parser.card_count:
        raise ContractError("personal feed source adsuploader-blog returned an incomplete article index")
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for card in parser.cards[:source["transport"]["maxItems"]]:
        if pipeline is not None:
            pipeline["parsedItems"] += 1
        path = card.get("path", "")
        url = f"https://adsuploader.com{path}"
        title = _normalise(card.get("title", ""))
        context = _normalise(card.get("description", ""))
        published = _date_from_feed(card.get("date"))
        if not title or not context or not published or url in seen:
            raise ContractError("personal feed source adsuploader-blog contains an invalid article card")
        parsed = urlsplit(url)
        if parsed.hostname not in source["transport"]["allowedContentHosts"]:
            raise ContractError("personal feed source adsuploader-blog contains an unapproved article host")
        seen.add(url)
        if pipeline is not None:
            pipeline["validItems"] += 1
        items.append({
            "key": url,
            "url": url,
            "title": title[:280],
            "publishedDate": published,
            "updatedDate": None,
            "matchEvidence": [],
            "sourceContext": context,
            "presentationContext": context,
            "presentationContextKind": "plain",
            "categories": [],
            "fingerprint": _fingerprint(url, title, published, context),
        })
    return items


def extract_items(
    source: dict[str, Any],
    body: str,
    pipeline: dict[str, Any] | None = None,
    discovery_source: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if source["parser"] == "rss":
        return _rss_items(source, body, pipeline, discovery_source)
    if source["parser"] == "github_releases":
        return _github_release_items(source, body, pipeline)
    if source["parser"] == "adsuploader_blog_html":
        return _adsuploader_blog_items(source, body, pipeline)
    raise ContractError(f"personal feed source {source['id']} has an unsupported parser")


def _freshness_date(raw: dict[str, Any], first_observed_at: str) -> str:
    """Return the source's newest known date, falling back only to observation.

    lastObservedAt intentionally does not participate: repeatedly seeing an old
    article must not keep it in the public feed forever.
    """
    dates = [value for value in (raw.get("publishedDate"), raw.get("updatedDate")) if value is not None]
    if dates:
        return max(dates)
    return datetime.fromisoformat(first_observed_at.replace("Z", "+00:00")).date().isoformat()


def _is_fresh(raw: dict[str, Any], first_observed_at: str, now: datetime, policy: dict[str, Any]) -> bool:
    cutoff = now.astimezone(timezone.utc).date() - timedelta(days=policy["maxItemAgeDays"])
    return _freshness_date(raw, first_observed_at) >= cutoff.isoformat()


def _filter_items(
    source: dict[str, Any],
    raw_items: list[dict[str, Any]],
    prior: dict[str, Any],
    generated_at: str,
    now: datetime,
    freshness_policy: dict[str, Any],
    pipeline: dict[str, Any],
    discovery_source: dict[str, Any] | list[dict[str, Any]] | None = None,
    discovery_links: dict[str, dict[str, tuple[list[str], int]]] | None = None,
    apply_source_relevance: bool = True,
    manual_exclusions: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], set[str]]:
    """Apply freshness and optional source relevance without retaining bodies.

    Jev-enabled collection deliberately supplies fresh, parsed candidates to
    the model without the legacy source-specific keyword prefilter.  The
    caller still controls the safety, parser, source, and freshness boundaries;
    this flag only governs the old semantic match.  The default preserves the
    deterministic pre-Jev path for rollback and direct unit-test callers.
    """
    accepted: list[dict[str, Any]] = []
    rejected_keys: set[str] = set()
    for raw in raw_items:
        existing = prior.get(raw["key"])
        first_observed_at = existing["firstObservedAt"] if existing else generated_at
        if not _is_fresh(raw, first_observed_at, now, freshness_policy):
            pipeline["freshnessExcludedItems"] += 1
            pipeline["excludedItems"] += 1
            rejected_keys.add(raw["key"])
            continue
        if discovery_source is not None:
            markup = raw.pop("sourceContextMarkup", "")
            # A human-excluded article must not be an origin for official-link
            # discovery. This does not exclude the same official URL when an
            # independent, non-excluded article links to it.
            for discovered in (discovery_source if isinstance(discovery_source, list) else [discovery_source]):
                links, deferred = (
                    ([], 0)
                    if _canonical_url(raw["url"]) in manual_exclusions
                    else _official_news_links(markup, discovered)
                )
                if discovery_links is not None:
                    discovery_links.setdefault(discovered["id"], {})[raw["key"]] = (links, deferred)
        if apply_source_relevance and "match" in source:
            evidence, group_matches = _match(source, raw["title"], raw["sourceContext"], raw["categories"])
        else:
            evidence, group_matches = raw["matchEvidence"], []
        for index, matched in enumerate(group_matches):
            if matched:
                pipeline["matchGroupMatches"][index] += 1
        if evidence is None:
            pipeline["relevanceExcludedItems"] += 1
            pipeline["excludedItems"] += 1
            rejected_keys.add(raw["key"])
            continue
        raw["matchEvidence"] = evidence
        if discovery_source is None:
            raw.pop("sourceContextMarkup", None)
        pipeline["matchedItems"] += 1
        accepted.append(raw)
    return accepted, rejected_keys


def _discover_links_from_article_pages(
    config: dict[str, Any],
    parsed_by_source: dict[str, list[dict[str, Any]]],
    discovery_by_origin: dict[str, list[dict[str, Any]]],
    discovery_links: dict[str, dict[str, dict[str, tuple[list[str], int]]]],
    pipeline: dict[str, Any],
    manual_exclusions: frozenset[str],
    fetch_body: Callable[[dict[str, Any], float], tuple[str, str]],
    timeout: float,
    reference_candidates: dict[str, dict[str, list[str]]] | None = None,
    scan_history: dict[str, dict[str, str]] | None = None,
    scanned_at: str | None = None,
) -> None:
    """Use bounded, best-effort article HTML only to augment eligible RSS links."""
    for origin in config["sources"]:
        discoveries = discovery_by_origin.get(origin["id"], [])
        if not discoveries:
            continue
        if not pipeline["sources"][origin["id"]]["fetched"]:
            continue
        stored_links = discovery_links.get(origin["id"], {})
        eligible_keys = {
            key
            for discovered in discoveries
            for key in stored_links.get(discovered["id"], {})
        }
        candidates = [
            raw for raw in parsed_by_source.get(origin["id"], [])
            if raw["key"] in eligible_keys and _canonical_url(raw["url"]) not in manual_exclusions
        ]
        history = (scan_history if scan_history is not None else {}).setdefault(origin["id"], {})
        def item_hash(raw: dict[str, Any]) -> str:
            return hashlib.sha256(raw["key"].encode("utf-8")).hexdigest()
        # Never-scanned articles first, then least recently attempted. Failed
        # requests also advance the rotation, so one blocked page cannot starve others.
        candidates.sort(key=lambda raw: (
            history.get(item_hash(raw), ""),
            any(stored_links.get(discovered["id"], {}).get(raw["key"], ([], 0))[0] for discovered in discoveries),
        ))
        current_hashes = {item_hash(raw) for raw in candidates}
        for key in list(history):
            if key not in current_hashes:
                del history[key]
        counts = pipeline["sources"][origin["id"]]
        counts["articlePagesDeferred"] = max(0, len(candidates) - MAX_ARTICLE_PAGE_FETCHES_PER_SOURCE)
        for raw in candidates[:MAX_ARTICLE_PAGE_FETCHES_PER_SOURCE]:
            counts["articlePagesAttempted"] += 1
            if scanned_at is not None:
                history[item_hash(raw)] = scanned_at
            request_source = {
                **origin,
                "fetchUrl": raw["url"],
                "parser": "article_page_html",
                "expectedContentTypes": ["text/html"],
                "transport": {
                    **origin["transport"],
                    "maxResponseBytes": min(origin["transport"]["maxResponseBytes"], MAX_ARTICLE_PAGE_BYTES),
                    "maxRedirects": 0,
                },
            }
            try:
                body, content_type = fetch_body(request_source, min(timeout, MAX_ARTICLE_PAGE_FETCH_SECONDS))
                if not isinstance(body, str) or (content_type or "").split(";", 1)[0].strip().lower() != "text/html":
                    raise ContractError("unofficial article page returned an unexpected response")
                if len(body.encode("utf-8")) > request_source["transport"]["maxResponseBytes"]:
                    raise ContractError("unofficial article page exceeds its byte limit")
                counts["articlePagesFetched"] += 1
                if reference_candidates is not None:
                    reference_candidates.setdefault(origin["id"], {})[raw["key"]] = _article_official_references(body)
                for discovered in discoveries:
                    previous, previous_deferred = stored_links[discovered["id"]][raw["key"]]
                    if discovered["id"] == ENGINEERING_SOURCE_ID:
                        citations = list(discover_engineering_citations(raw["url"], body))
                        stored_links[discovered["id"]][raw["key"]] = (citations, 0)
                        counts["articlePageDiscoveredLinks"] += len(citations)
                        continue
                    page_links, page_deferred = _official_news_links(body, discovered, article_only=True)
                    combined = list(dict.fromkeys([*previous, *page_links]))
                    maximum = discovered["discovery"]["maxLinksPerSourceItem"]
                    selected = combined[:maximum]
                    counts["articlePageDiscoveredLinks"] += len(set(selected) - set(previous))
                    stored_links[discovered["id"]][raw["key"]] = (
                        selected,
                        previous_deferred + page_deferred + max(0, len(combined) - maximum),
                    )
            except (ContractError, OSError, ValueError, urllib.error.URLError):
                # An article page is optional. Never persist or log its body,
                # URL, or exception, and never fail the direct RSS source.
                counts["articlePagesRejected"] += 1


def _validate_presentation(value: Any, fingerprint: str | None, label: str, policy: dict[str, Any]) -> dict[str, Any]:
    presentation = _expect_keys(
        value,
        {"schemaVersion", "status", "shortHeadlineJa", "summaryJa", "sourceFingerprint", "generatedAt"},
        label,
    )
    if presentation["schemaVersion"] != PRESENTATION_SCHEMA_VERSION:
        raise ContractError(f"{label}.schemaVersion must be {PRESENTATION_SCHEMA_VERSION}")
    if presentation["status"] not in PRESENTATION_STATUSES:
        raise ContractError(f"{label}.status is unsupported")
    if not isinstance(presentation["sourceFingerprint"], str) or not re.fullmatch(r"[a-f0-9]{64}", presentation["sourceFingerprint"]):
        raise ContractError(f"{label}.sourceFingerprint must be a SHA-256 hash")
    if fingerprint is not None and presentation["sourceFingerprint"] != fingerprint:
        raise ContractError(f"{label}.sourceFingerprint must match the item fingerprint")
    generated = presentation["status"] == "generated"
    for field in ("shortHeadlineJa", "summaryJa"):
        value = presentation[field]
        if generated:
            maximum = policy["shortHeadlineMaxChars"] if field == "shortHeadlineJa" else policy["summaryMaxChars"]
            if len(_text(value, f"{label}.{field}")) > maximum:
                raise ContractError(f"{label}.{field} exceeds its configured length")
        elif value is not None:
            raise ContractError(f"{label}.{field} must be null while pending")
    _timestamp(presentation["generatedAt"], f"{label}.generatedAt", nullable=not generated)
    if generated and presentation["generatedAt"] is None:
        raise ContractError(f"{label}.generatedAt is required when generated")
    if not generated and presentation["generatedAt"] is not None:
        raise ContractError(f"{label}.generatedAt must be null while pending")
    return presentation


def _sha256_text(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


class PresentationOutput(dict[str, str]):
    """Generated fields with a non-persisted, log-safe generation path."""

    def __init__(self, values: dict[str, str], path: str) -> None:
        super().__init__(values)
        self.path = path if path in PRESENTATION_PATHS else "legacy"


def _presentation_path(value: dict[str, str]) -> str:
    return value.path if isinstance(value, PresentationOutput) else "legacy"


def _missing_presentation_field(input_hash: str) -> dict[str, Any]:
    return {"status": "missing", "value": None, "inputHash": input_hash, "generatedAt": None, "reviewedAt": None}


def _machine_presentation_field(value: str, input_hash: str, generated_at: str) -> dict[str, Any]:
    return {"status": "machine", "value": value, "inputHash": input_hash, "generatedAt": generated_at, "reviewedAt": None}


def _locale_from_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """Expose derived legacy keys while `fields` remains the persistence unit."""
    headline = fields["shortHeadline"]
    summary = fields["summary"]
    completed = all(field["status"] in {"machine", "reviewed"} for field in (headline, summary))
    reviewed = completed and all(field["status"] == "reviewed" for field in (headline, summary))
    return {
        "status": "reviewed" if reviewed else "machine" if completed else "missing",
        "shortHeadline": headline["value"],
        "summary": summary["value"],
        "inputHash": headline["inputHash"],
        "generatedAt": max((field["generatedAt"] for field in (headline, summary) if field["generatedAt"]), default=None) if completed else None,
        "reviewedAt": max((field["reviewedAt"] for field in (headline, summary) if field["reviewedAt"]), default=None) if reviewed else None,
        "fields": fields,
    }


def _missing_bilingual_presentation(fingerprint: str, generator_revision: str) -> dict[str, Any]:
    english_input_hash = _sha256_text(fingerprint, generator_revision)
    japanese_input_hash = _sha256_text("missing", "missing", generator_revision)
    return {
        "schemaVersion": BILINGUAL_PRESENTATION_FIELDS_SCHEMA_VERSION,
        "sourceFingerprint": fingerprint,
        "generatorRevision": generator_revision,
        "locales": {
            "en": _locale_from_fields({
                    "shortHeadline": _missing_presentation_field(english_input_hash),
                    "summary": _missing_presentation_field(english_input_hash),
                }),
            "ja": _locale_from_fields({
                    "shortHeadline": _missing_presentation_field(japanese_input_hash),
                    "summary": _missing_presentation_field(japanese_input_hash),
                }),
        },
    }


def _missing_bilingual_presentation_v2(fingerprint: str, generator_revision: str) -> dict[str, Any]:
    """Retain the historic v3 public-feed migration contract."""
    english_input_hash = _sha256_text(fingerprint, generator_revision)
    japanese_input_hash = _sha256_text("missing", "missing", generator_revision)
    return {
        "schemaVersion": BILINGUAL_PRESENTATION_SCHEMA_VERSION,
        "sourceFingerprint": fingerprint,
        "generatorRevision": generator_revision,
        "locales": {
            "en": {"status": "missing", "shortHeadline": None, "summary": None, "inputHash": english_input_hash, "generatedAt": None, "reviewedAt": None},
            "ja": {"status": "missing", "shortHeadline": None, "summary": None, "inputHash": japanese_input_hash, "generatedAt": None, "reviewedAt": None},
        },
    }


def _validate_bilingual_locale(
    value: Any,
    label: str,
    *,
    expected_input_hash: str | None = None,
) -> dict[str, Any]:
    locale = _expect_keys(
        value,
        {"status", "shortHeadline", "summary", "inputHash", "generatedAt", "reviewedAt"},
        label,
    )
    if locale["status"] not in BILINGUAL_PRESENTATION_STATUSES:
        raise ContractError(f"{label}.status is unsupported")
    if not isinstance(locale["inputHash"], str) or not re.fullmatch(r"[a-f0-9]{64}", locale["inputHash"]):
        raise ContractError(f"{label}.inputHash must be a SHA-256 hash")
    if expected_input_hash is not None and locale["inputHash"] != expected_input_hash:
        raise ContractError(f"{label}.inputHash does not match its immutable input")
    status = locale["status"]
    if status == "missing":
        if locale["shortHeadline"] is not None or locale["summary"] is not None:
            raise ContractError(f"{label} missing values must not contain generated text")
        if locale["generatedAt"] is not None or locale["reviewedAt"] is not None:
            raise ContractError(f"{label} missing values must not have timestamps")
        return locale
    for field, maximum in (("shortHeadline", 240), ("summary", 1600)):
        if len(_text(locale[field], f"{label}.{field}")) > maximum:
            raise ContractError(f"{label}.{field} exceeds its maximum length")
    _timestamp(locale["generatedAt"], f"{label}.generatedAt")
    if status == "machine":
        if locale["reviewedAt"] is not None:
            raise ContractError(f"{label}.reviewedAt must be null for machine output")
    else:
        _timestamp(locale["reviewedAt"], f"{label}.reviewedAt")
    return locale


def _validate_presentation_field(value: Any, label: str, maximum: int, *, expected_input_hash: str | None = None) -> dict[str, Any]:
    field = _expect_keys(value, {"status", "value", "inputHash", "generatedAt", "reviewedAt"}, label)
    if field["status"] not in BILINGUAL_PRESENTATION_STATUSES:
        raise ContractError(f"{label}.status is unsupported")
    if not isinstance(field["inputHash"], str) or not re.fullmatch(r"[a-f0-9]{64}", field["inputHash"]):
        raise ContractError(f"{label}.inputHash must be a SHA-256 hash")
    if expected_input_hash is not None and field["inputHash"] != expected_input_hash:
        raise ContractError(f"{label}.inputHash does not match its immutable input")
    if field["status"] == "missing":
        if field["value"] is not None or field["generatedAt"] is not None or field["reviewedAt"] is not None:
            raise ContractError(f"{label} missing values must not contain text or timestamps")
        return field
    if len(_text(field["value"], f"{label}.value")) > maximum:
        raise ContractError(f"{label}.value exceeds its maximum length")
    _timestamp(field["generatedAt"], f"{label}.generatedAt")
    if field["status"] == "machine":
        if field["reviewedAt"] is not None:
            raise ContractError(f"{label}.reviewedAt must be null for machine output")
    else:
        _timestamp(field["reviewedAt"], f"{label}.reviewedAt")
    return field


def _validate_bilingual_fields_locale(value: Any, label: str, *, expected_input_hash: str, historical_hashes: dict[str, set[str]] | None = None) -> dict[str, Any]:
    locale = _expect_keys(value, {"status", "shortHeadline", "summary", "inputHash", "generatedAt", "reviewedAt", "fields"}, label)
    fields = _expect_keys(locale["fields"], set(PRESENTATION_FIELDS), f"{label}.fields")
    for field, maximum in (("shortHeadline", 240), ("summary", 1600)):
        entry = fields[field]
        allowed = historical_hashes.get(field) if historical_hashes and entry["status"] in {"machine", "reviewed"} else None
        if allowed is not None and entry["inputHash"] in allowed:
            _validate_presentation_field(entry, f"{label}.fields.{field}", maximum)
        else:
            _validate_presentation_field(entry, f"{label}.fields.{field}", maximum, expected_input_hash=expected_input_hash)
    expected = _locale_from_fields(fields)
    for key in ("status", "shortHeadline", "summary", "inputHash", "generatedAt", "reviewedAt"):
        if locale[key] != expected[key]:
            raise ContractError(f"{label}.{key} must match its fields")
    return locale


def _validate_bilingual_presentation(value: Any, fingerprint: str | None, label: str) -> dict[str, Any]:
    presentation = _expect_keys(
        value,
        {"schemaVersion", "sourceFingerprint", "generatorRevision", "locales"},
        label,
    )
    if presentation["schemaVersion"] not in {BILINGUAL_PRESENTATION_SCHEMA_VERSION, BILINGUAL_PRESENTATION_FIELDS_SCHEMA_VERSION}:
        raise ContractError(f"{label}.schemaVersion is unsupported")
    if not isinstance(presentation["sourceFingerprint"], str) or not re.fullmatch(r"[a-f0-9]{64}", presentation["sourceFingerprint"]):
        raise ContractError(f"{label}.sourceFingerprint must be a SHA-256 hash")
    if fingerprint is not None and presentation["sourceFingerprint"] != fingerprint:
        raise ContractError(f"{label}.sourceFingerprint must match the item fingerprint")
    generator_revision = _expect_identifier(presentation["generatorRevision"], f"{label}.generatorRevision")
    locales = _expect_keys(presentation["locales"], set(SUPPORTED_LOCALES), f"{label}.locales")
    english_expected = _sha256_text(presentation["sourceFingerprint"], generator_revision)
    if presentation["schemaVersion"] == BILINGUAL_PRESENTATION_SCHEMA_VERSION:
        english = _validate_bilingual_locale(locales["en"], f"{label}.locales.en", expected_input_hash=english_expected)
        japanese_expected = _sha256_text(english["shortHeadline"] or "missing", english["summary"] or "missing", generator_revision)
        _validate_bilingual_locale(locales["ja"], f"{label}.locales.ja", expected_input_hash=japanese_expected)
        return presentation
    english = _validate_bilingual_fields_locale(locales["en"], f"{label}.locales.en", expected_input_hash=english_expected)
    english_fields = english["fields"]
    japanese_expected = _sha256_text(
        english_fields["shortHeadline"]["value"] or "missing",
        english_fields["summary"]["value"] or "missing",
        generator_revision,
    )
    # A Japanese field may have been generated while an English field was
    # missing. Filling that English field later must not erase reviewed text or
    # rewrite the input hash of already generated Japanese text. Only hashes
    # derived from English values available at the Japanese generation time
    # are valid historical inputs.
    historical_hashes: dict[str, set[str]] = {}
    for field_name, japanese_field in locales["ja"]["fields"].items():
        if japanese_field["status"] not in {"machine", "reviewed"}:
            continue
        generated_at = _timestamp(japanese_field["generatedAt"], f"{label}.locales.ja.fields.{field_name}.generatedAt")
        generated_time = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
        prior_values = []
        for english_field in (english_fields["shortHeadline"], english_fields["summary"]):
            values = [english_field["value"] or "missing"]
            if (english_field["generatedAt"] and japanese_field["generatedAt"]
                    and datetime.fromisoformat(english_field["generatedAt"].replace("Z", "+00:00")) > generated_time):
                values.append("missing")
            prior_values.append(values)
        historical_hashes[field_name] = {
            _sha256_text(headline, summary, generator_revision)
            for headline in prior_values[0] for summary in prior_values[1]
        }
    _validate_bilingual_fields_locale(locales["ja"], f"{label}.locales.ja", expected_input_hash=japanese_expected, historical_hashes=historical_hashes)
    return presentation


def _migrate_bilingual_presentation_v2_to_v3(value: dict[str, Any]) -> dict[str, Any]:
    """Split an already-validated locale pair into independently stored fields."""
    if value.get("schemaVersion") == BILINGUAL_PRESENTATION_FIELDS_SCHEMA_VERSION:
        return value
    if value.get("schemaVersion") != BILINGUAL_PRESENTATION_SCHEMA_VERSION:
        raise ContractError("presentation migration accepts only v2")
    result = copy.deepcopy(value)
    result["schemaVersion"] = BILINGUAL_PRESENTATION_FIELDS_SCHEMA_VERSION
    for locale in SUPPORTED_LOCALES:
        old = value["locales"][locale]
        fields: dict[str, Any] = {}
        for field in PRESENTATION_FIELDS:
            field_value = old[field]
            if old["status"] == "missing":
                fields[field] = _missing_presentation_field(old["inputHash"])
            else:
                fields[field] = {
                    "status": old["status"],
                    "value": field_value,
                    "inputHash": old["inputHash"],
                    "generatedAt": old["generatedAt"],
                    "reviewedAt": old["reviewedAt"],
                }
        result["locales"][locale] = _locale_from_fields(fields)
    return result


def _migrate_presentation_fields_in_state(state: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Upgrade cached presentation values without changing feed/state provenance."""
    migrated = copy.deepcopy(state)
    for source_state in migrated["sources"].values():
        for record in source_state["items"].values():
            record["presentation"] = _migrate_bilingual_presentation_v2_to_v3(record["presentation"])
    validate_state(migrated, config)
    return migrated


def validate_v3_json_schema(payload: Any, schema_path: Path = DEFAULT_V3_SCHEMA) -> None:
    """Execute the versioned JSON Schema independently of Python shape checks."""
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as error:
        raise ContractError("Personal Feed v3 JSON Schema validation requires jsonschema") from error
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractError(f"unable to load Personal Feed v3 JSON Schema: {schema_path}") from error
    errors = sorted(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload), key=lambda item: list(item.absolute_path))
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.absolute_path) or "root"
        raise ContractError(f"personal feed v3 violates JSON Schema at {location}: {error.message}")


def validate_v4_json_schema(payload: Any, schema_path: Path = DEFAULT_V4_SCHEMA) -> None:
    """Execute the lane-aware public-feed schema independently of Python checks."""
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as error:
        raise ContractError("Personal Feed v4 JSON Schema validation requires jsonschema") from error
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractError(f"unable to load Personal Feed v4 JSON Schema: {schema_path}") from error
    errors = sorted(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload), key=lambda item: list(item.absolute_path))
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.absolute_path) or "root"
        raise ContractError(f"personal feed v4 violates JSON Schema at {location}: {error.message}")


def validate_v5_json_schema(payload: Any, schema_path: Path = DEFAULT_V5_SCHEMA) -> None:
    """Execute the source-and-recency public-feed schema independently of Python checks."""
    try:
        from jsonschema import Draft202012Validator, FormatChecker
    except ImportError as error:
        raise ContractError("Personal Feed v5 JSON Schema validation requires jsonschema") from error
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractError(f"unable to load Personal Feed v5 JSON Schema: {schema_path}") from error
    errors = sorted(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload), key=lambda item: list(item.absolute_path))
    if errors:
        error = errors[0]
        location = ".".join(str(part) for part in error.absolute_path) or "root"
        raise ContractError(f"personal feed v5 violates JSON Schema at {location}: {error.message}")


def _empty_presentation_retry_queue() -> dict[str, Any]:
    return {"schemaVersion": PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION, "entries": []}


def _retry_queue_key(source_id: str, item_key: str, locale: str) -> tuple[str, str, str]:
    return source_id, item_key, locale


def _retry_queue_map(queue: dict[str, Any] | None) -> dict[tuple[str, str, str], dict[str, Any]]:
    if not queue:
        return {}
    return {
        _retry_queue_key(entry["sourceId"], entry["itemKey"], entry["locale"]): entry
        for entry in queue["entries"]
    }


def _migrate_presentation_retry_queue(queue: dict[str, Any] | None) -> dict[str, Any]:
    """Upgrade queue metadata without guessing a legacy provider error code.

    v1 recorded only a broad HTTP status. It must not be treated as an exact
    provider classification, so the migration explicitly labels it legacy.
    """
    if not queue or queue.get("schemaVersion") != LEGACY_PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION:
        return queue or _empty_presentation_retry_queue()
    return {
        "schemaVersion": PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION,
        "entries": [
            {**entry, "lastProviderErrorCode": LEGACY_UNKNOWN_PROVIDER_ERROR_CODE}
            for entry in queue["entries"]
        ],
    }


def _retry_queue_payload(entries: dict[tuple[str, str, str], dict[str, Any]]) -> dict[str, Any]:
    return {
        "schemaVersion": PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION,
        "entries": [entries[key] for key in sorted(entries)],
    }


def _validate_presentation_retry_queue(
    value: Any,
    config: dict[str, Any],
    sources: dict[str, Any],
) -> dict[str, Any]:
    queue = _expect_keys(value, {"schemaVersion", "entries"}, "personal feed presentationRetryQueue")
    version = queue["schemaVersion"]
    if version not in {LEGACY_PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION, PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION}:
        raise ContractError("personal feed presentationRetryQueue schemaVersion is unsupported")
    if not isinstance(queue["entries"], list):
        raise ContractError("personal feed presentationRetryQueue.entries must be an array")
    seen: set[tuple[str, str, str]] = set()
    for index, entry in enumerate(queue["entries"]):
        label = f"personal feed presentationRetryQueue.entries[{index}]"
        expected_keys = {"sourceId", "itemKey", "fingerprint", "locale", "failureCount", "lastFailureAt", "nextRetryAt", "lastFailureCode", "quarantined"}
        if version == PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION:
            expected_keys.add("lastProviderErrorCode")
        entry = _expect_keys(entry, expected_keys, label)
        source_id = _expect_identifier(entry["sourceId"], f"{label}.sourceId")
        if source_id not in sources:
            raise ContractError(f"{label}.sourceId is unknown")
        item_key = _text(entry["itemKey"], f"{label}.itemKey")
        locale = entry["locale"]
        if locale not in SUPPORTED_LOCALES:
            raise ContractError(f"{label}.locale is unsupported")
        key = _retry_queue_key(source_id, item_key, locale)
        if key in seen:
            raise ContractError(f"{label} duplicates another queue entry")
        seen.add(key)
        if not isinstance(entry["fingerprint"], str) or not re.fullmatch(r"[a-f0-9]{64}", entry["fingerprint"]):
            raise ContractError(f"{label}.fingerprint must be a SHA-256 hash")
        _limit(entry["failureCount"], f"{label}.failureCount", 1, PRESENTATION_RETRY_MAX_FAILURES)
        _timestamp(entry["lastFailureAt"], f"{label}.lastFailureAt")
        _timestamp(entry["nextRetryAt"], f"{label}.nextRetryAt", nullable=True)
        if not isinstance(entry["lastFailureCode"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.:-]{0,63}", entry["lastFailureCode"]):
            raise ContractError(f"{label}.lastFailureCode must be a safe reason code")
        if version == PRESENTATION_RETRY_QUEUE_SCHEMA_VERSION:
            provider_code = entry["lastProviderErrorCode"]
            if provider_code is not None and (
                not isinstance(provider_code, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.:-]{0,63}", provider_code)
            ):
                raise ContractError(f"{label}.lastProviderErrorCode must be a safe reason code or null")
        if not isinstance(entry["quarantined"], bool):
            raise ContractError(f"{label}.quarantined must be a boolean")
        if entry["quarantined"] and entry["nextRetryAt"] is not None:
            raise ContractError(f"{label}.nextRetryAt must be null while quarantined")
        if not entry["quarantined"] and entry["nextRetryAt"] is None:
            raise ContractError(f"{label}.nextRetryAt is required before quarantine")
        item = sources[source_id]["items"].get(item_key)
        if item is None:
            raise ContractError(f"{label}.itemKey does not reference a retained item")
        if item["fingerprint"] != entry["fingerprint"]:
            raise ContractError(f"{label}.fingerprint must match the retained item")
        if item.get("publicationStatus") is not None and item["publicationStatus"] != PUBLICATION_INCLUDED:
            raise ContractError(f"{label} cannot reference a non-public item")
        if item.get("lane") is not None and item["lane"] not in {"action", "watch"}:
            raise ContractError(f"{label} cannot reference a non-public lane")
        presentation = item["presentation"]
        completed = (
            presentation["locales"][locale]["status"] in {"machine", "reviewed"}
            if presentation["schemaVersion"] == BILINGUAL_PRESENTATION_SCHEMA_VERSION
            else _locale_presentation_complete(presentation, locale)
        )
        if completed:
            raise ContractError(f"{label} cannot queue a completed locale")
    return queue


def _retry_is_due(entry: dict[str, Any] | None, now: datetime) -> bool:
    if entry is None:
        return True
    if entry["quarantined"] or entry["nextRetryAt"] is None:
        return False
    retry_at = datetime.fromisoformat(entry["nextRetryAt"].replace("Z", "+00:00"))
    return retry_at <= now.astimezone(timezone.utc)


def _record_retry_failure(
    queue: dict[tuple[str, str, str], dict[str, Any]],
    source_id: str,
    item_key: str,
    fingerprint: str,
    locale: str,
    code: str,
    now: str,
    provider_error_code: str | None = None,
) -> None:
    key = _retry_queue_key(source_id, item_key, locale)
    previous = queue.get(key)
    failure_count = (previous["failureCount"] if previous else 0) + 1
    failure_count = min(failure_count, PRESENTATION_RETRY_MAX_FAILURES)
    quarantined = failure_count >= PRESENTATION_RETRY_MAX_FAILURES
    next_retry_at = None
    if not quarantined:
        delay = min(
            PRESENTATION_RETRY_BASE_DELAY_SECONDS * (2 ** (failure_count - 1)),
            PRESENTATION_RETRY_MAX_DELAY_SECONDS,
        )
        retry_at = datetime.fromisoformat(now.replace("Z", "+00:00")) + timedelta(seconds=delay)
        next_retry_at = _now(retry_at)
    queue[key] = {
        "sourceId": source_id,
        "itemKey": item_key,
        "fingerprint": fingerprint,
        "locale": locale,
        "failureCount": failure_count,
        "lastFailureAt": now,
        "nextRetryAt": next_retry_at,
        "lastFailureCode": code,
        "lastProviderErrorCode": provider_error_code,
        "quarantined": quarantined,
    }


def _provider_error_code(error: Exception) -> str | None:
    value = getattr(error, "provider_error_code", None)
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.:-]{0,63}", value):
        return None
    return value


def _release_json_validate_failed_quarantine(
    queue: dict[tuple[str, str, str], dict[str, Any]],
) -> set[tuple[str, str, str]]:
    """Release only exact v2 ``json_validate_failed`` quarantines.

    Legacy v1 entries are deliberately excluded: their provider code was never
    stored, so an HTTP 400 alone cannot prove it was a schema-validation error.
    """
    released: set[tuple[str, str, str]] = set()
    for key, entry in list(queue.items()):
        if entry["quarantined"] and entry.get("lastProviderErrorCode") == JSON_VALIDATE_FAILED_PROVIDER_ERROR_CODE:
            del queue[key]
            released.add(key)
    return released


def _release_legacy_http_400_quarantine(
    queue: dict[tuple[str, str, str], dict[str, Any]],
) -> set[tuple[str, str, str]]:
    """Release the reviewed legacy HTTP-400 cohort, never automatic retries.

    This path exists only because v1 queue entries predate provider error-code
    storage. The workflow requires an explicit operator input after reviewing
    the corresponding run log; it never runs on a schedule.
    """
    released: set[tuple[str, str, str]] = set()
    for key, entry in list(queue.items()):
        if not entry["quarantined"]:
            continue
        if entry.get("lastProviderErrorCode") != LEGACY_UNKNOWN_PROVIDER_ERROR_CODE:
            continue
        if entry["lastFailureCode"] != "http_400":
            continue
        del queue[key]
        released.add(key)
    return released


def validate_state(payload: Any, config: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ContractError("personal feed state must be an object")
    expected_state_keys = {"schemaVersion", "updatedAt", "sources"}
    if "presentationRetryQueue" in payload:
        expected_state_keys.add("presentationRetryQueue")
    if "articlePageScans" in payload:
        expected_state_keys.add("articlePageScans")
    if "engineeringDiscovery" in payload:
        expected_state_keys.add("engineeringDiscovery")
    state = _expect_keys(payload, expected_state_keys, "personal feed state")
    if state["schemaVersion"] not in {LEGACY_STATE_SCHEMA_VERSION, STATE_SCHEMA_VERSION, STATE_V3_SCHEMA_VERSION, STATE_V4_SCHEMA_VERSION, STATE_V5_SCHEMA_VERSION}:
        raise ContractError(f"personal feed state schemaVersion must be {LEGACY_STATE_SCHEMA_VERSION}, {STATE_SCHEMA_VERSION}, {STATE_V3_SCHEMA_VERSION}, {STATE_V4_SCHEMA_VERSION}, or {STATE_V5_SCHEMA_VERSION}")
    if "presentationRetryQueue" in payload and state["schemaVersion"] not in {STATE_V3_SCHEMA_VERSION, STATE_V4_SCHEMA_VERSION, STATE_V5_SCHEMA_VERSION}:
        raise ContractError("personal feed presentationRetryQueue requires the v3, v4, or v5 state schema")
    _timestamp(state["updatedAt"], "personal feed state.updatedAt", nullable=True)
    if not isinstance(state["sources"], dict):
        raise ContractError("personal feed state.sources must be an object")
    valid_ids = {source["id"] for source in _all_sources(config)}
    scans = state.get("articlePageScans", {})
    if "engineeringDiscovery" in state:
        engineering_origins = {
            origin for source in config["discoveredSources"] if source["id"] == ENGINEERING_SOURCE_ID
            for origin in source["discovery"]["fromSourceIds"]
        }
        if state["schemaVersion"] != STATE_V5_SCHEMA_VERSION or ENGINEERING_SOURCE_ID not in valid_ids:
            raise ContractError("Engineering queue requires a configured v5 source")
        try:
            validate_engineering_queue(state["engineeringDiscovery"], engineering_origins)
        except ValueError as error:
            raise ContractError("Invalid Engineering discovery state") from error
    scan_source_ids = {origin for source in config["discoveredSources"] for origin in source["discovery"]["fromSourceIds"]}
    if not isinstance(scans, dict) or set(scans) - scan_source_ids or (scans and state["schemaVersion"] != STATE_V5_SCHEMA_VERSION):
        raise ContractError("personal feed articlePageScans has unsupported sources or schema")
    for entries in scans.values():
        if not isinstance(entries, dict) or len(entries) > 1000:
            raise ContractError("personal feed articlePageScans entries must be bounded")
        for key, timestamp in entries.items():
            if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{64}", key):
                raise ContractError("personal feed articlePageScans key must be a SHA-256 hash")
            _timestamp(timestamp, "personal feed articlePageScans timestamp")
    if set(state["sources"]) - valid_ids:
        raise ContractError("personal feed state has an unknown source")
    for source_id, source_state in state["sources"].items():
        expected_source_keys = {"items"}
        if state["schemaVersion"] in {STATE_V3_SCHEMA_VERSION, STATE_V4_SCHEMA_VERSION, STATE_V5_SCHEMA_VERSION}:
            expected_source_keys.add("relevanceRevision")
        source_payload = _expect_keys(source_state, expected_source_keys, f"personal feed state.sources.{source_id}")
        if state["schemaVersion"] in {STATE_V3_SCHEMA_VERSION, STATE_V4_SCHEMA_VERSION, STATE_V5_SCHEMA_VERSION}:
            _expect_identifier(source_payload["relevanceRevision"], f"personal feed state.sources.{source_id}.relevanceRevision")
        if not isinstance(source_payload["items"], dict):
            raise ContractError(f"personal feed state.sources.{source_id}.items must be an object")
        for key, item in source_payload["items"].items():
            _text(key, f"personal feed state.sources.{source_id} key")
            expected = {"url", "title", "publishedDate", "updatedDate", "matchEvidence", "fingerprint", "firstObservedAt", "lastObservedAt"}
            if state["schemaVersion"] in {STATE_SCHEMA_VERSION, STATE_V3_SCHEMA_VERSION, STATE_V4_SCHEMA_VERSION, STATE_V5_SCHEMA_VERSION}:
                expected.add("presentation")
            if state["schemaVersion"] == STATE_V4_SCHEMA_VERSION:
                expected.update({"lane", "laneEvidence"})
            if state["schemaVersion"] == STATE_V5_SCHEMA_VERSION:
                expected.update({"publicationStatus", "publicationEvidence"})
                if "officialReferences" in item:
                    expected.add("officialReferences")
            entry = _expect_keys(item, expected, f"personal feed state.sources.{source_id}.items.{key}")
            _expect_https_url(entry["url"], "personal feed state item.url")
            _text(entry["title"], "personal feed state item.title")
            _date(entry["publishedDate"], "personal feed state item.publishedDate", nullable=True)
            _date(entry["updatedDate"], "personal feed state item.updatedDate", nullable=True)
            if not isinstance(entry["matchEvidence"], list) or not all(isinstance(value, str) for value in entry["matchEvidence"]):
                raise ContractError("personal feed state item.matchEvidence must be a string array")
            if not isinstance(entry["fingerprint"], str) or not re.fullmatch(r"[a-f0-9]{64}", entry["fingerprint"]):
                raise ContractError("personal feed state item.fingerprint must be a SHA-256 hash")
            _timestamp(entry["firstObservedAt"], "personal feed state item.firstObservedAt")
            _timestamp(entry["lastObservedAt"], "personal feed state item.lastObservedAt")
            if "officialReferences" in entry:
                configured_source = next(source for source in _all_sources(config) if source["id"] == source_id)
                if state["schemaVersion"] != STATE_V5_SCHEMA_VERSION or configured_source["classification"] != "unofficial":
                    raise ContractError("official references require an unofficial v5 source")
                _validate_official_references(entry["officialReferences"], "personal feed state item.officialReferences")
            if state["schemaVersion"] == STATE_SCHEMA_VERSION:
                _validate_presentation(
                    entry["presentation"],
                    entry["fingerprint"],
                    "personal feed state item.presentation",
                    config["policies"]["bilingualPresentation"],
                )
            elif state["schemaVersion"] == STATE_V3_SCHEMA_VERSION:
                _validate_bilingual_presentation(
                    entry["presentation"],
                    entry["fingerprint"],
                    "personal feed state item.presentation",
                )
            elif state["schemaVersion"] == STATE_V4_SCHEMA_VERSION:
                if entry["lane"] not in LEGACY_LANES:
                    raise ContractError("personal feed state item.lane is unsupported")
                if not isinstance(entry["laneEvidence"], list) or not entry["laneEvidence"] or not all(isinstance(value, str) and value for value in entry["laneEvidence"]):
                    raise ContractError("personal feed state item.laneEvidence must be a non-empty string array")
                _validate_bilingual_presentation(
                    entry["presentation"],
                    entry["fingerprint"],
                    "personal feed state item.presentation",
                )
            elif state["schemaVersion"] == STATE_V5_SCHEMA_VERSION:
                if entry["publicationStatus"] not in PUBLICATION_STATUSES:
                    raise ContractError("personal feed state item.publicationStatus is unsupported")
                if not isinstance(entry["publicationEvidence"], list) or not entry["publicationEvidence"] or not all(isinstance(value, str) and value for value in entry["publicationEvidence"]):
                    raise ContractError("personal feed state item.publicationEvidence must be a non-empty string array")
                _validate_bilingual_presentation(
                    entry["presentation"],
                    entry["fingerprint"],
                    "personal feed state item.presentation",
                )
    queue = state.get("presentationRetryQueue", _empty_presentation_retry_queue())
    _validate_presentation_retry_queue(queue, config, state["sources"])
    return state


def _now(now: datetime) -> str:
    if now.tzinfo is None:
        raise ContractError("personal feed now must include a timezone")
    return now.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _source_descriptor(source: dict[str, Any]) -> dict[str, Any]:
    return {key: source[key] for key in ("id", "name", "classification", "sourceUrl", "platforms")}


def _source_descriptor_v3(source: dict[str, Any]) -> dict[str, Any]:
    return {key: source[key] for key in ("id", "name", "classification", "sourceUrl", "contentLanguage", "platformIds")}


def _source_descriptors(config: dict[str, Any], active_discovered_ids: set[str] | None = None) -> list[dict[str, Any]]:
    descriptors = [_source_descriptor(source) for source in config["sources"]]
    if active_discovered_ids:
        descriptors.extend(
            _source_descriptor(source)
            for source in config["discoveredSources"]
            if source["id"] in active_discovered_ids
        )
    return descriptors


def _source_descriptors_v3(config: dict[str, Any], active_discovered_ids: set[str] | None = None) -> list[dict[str, Any]]:
    descriptors = [_source_descriptor_v3(source) for source in config["sources"]]
    if active_discovered_ids:
        descriptors.extend(
            _source_descriptor_v3(source)
            for source in config["discoveredSources"]
            if source["id"] in active_discovered_ids
        )
    return descriptors


def _sort_key(item: dict[str, Any]) -> tuple[str, str]:
    dates = [value for value in (item["publishedDate"], item["updatedDate"]) if value]
    return (max(dates) if dates else item["firstObservedAt"], item["id"])


OFFICIAL_ARCHIVE_DAYS = 365


def official_archive_date(record: dict[str, Any], as_of: date) -> tuple[date, str] | None:
    dates = [
        (date.fromisoformat(record[field]), label)
        for field, label in (("publishedDate", "published"), ("updatedDate", "updated"))
        if record[field] is not None
    ]
    cutoff = as_of - timedelta(days=OFFICIAL_ARCHIVE_DAYS)
    available = [(value, kind) for value, kind in dates if cutoff <= value <= as_of]
    # Use the newest known date, preferring publication if both dates coincide.
    return max(available, key=lambda item: (item[0], item[1] == "published"), default=None)


def build_feed(
    state: dict[str, Any],
    config: dict[str, Any],
    generated_at: str,
    manual_exclusions: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    generated = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    as_of = generated.date()
    active_discovered_ids = {
        source["id"]
        for source in config["discoveredSources"]
        if state["sources"].get(source["id"], {"items": {}})["items"]
    }
    for source in _all_sources(config):
        if not source.get("publishEnabled", True):
            continue
        for key, record in state["sources"].get(source["id"], {"items": {}})["items"].items():
            if record.get("publicationStatus") != PUBLICATION_INCLUDED:
                continue
            if (source["classification"] == "official"
                    and (record["publishedDate"] or record["updatedDate"])
                    and not official_archive_date(record, as_of)):
                continue
            if _canonical_url(record["url"]) in manual_exclusions:
                continue
            references = [
                url for url in record.get("officialReferences", [])
                if _canonical_url(url) not in manual_exclusions
            ]
            items.append({
                "id": f"{source['id']}-{record['fingerprint'][:20]}",
                "sourceId": source["id"],
                "title": record["title"],
                "url": record["url"],
                "publishedDate": record["publishedDate"],
                "updatedDate": record["updatedDate"],
                "firstObservedAt": record["firstObservedAt"],
                "lastObservedAt": record["lastObservedAt"],
                "platformIds": source["platformIds"],
                "matchEvidence": record["matchEvidence"],
                "presentation": record["presentation"],
                **({"officialReferences": references} if source["classification"] == "unofficial" and references else {}),
            })
    items.sort(key=_sort_key, reverse=True)
    limit = config["policies"]["maxPublishedItems"]
    official = {s["id"] for s in _all_sources(config) if s["classification"] == "official"}
    # Keep the normal selection intact and include verified official overflow.
    items = items[:limit] + [
        item for item in items[limit:]
        if item["sourceId"] in official and official_archive_date(item, as_of)
    ]
    return {
        "schemaVersion": FEED_V5_SCHEMA_VERSION,
        "defaultLocale": "en",
        "availableLocales": list(SUPPORTED_LOCALES),
        "generatedAt": generated_at,
        "sources": _source_descriptors_v3(config, active_discovered_ids),
        "items": items,
    }


def assert_no_manual_exclusions(feed: dict[str, Any], manual_exclusions: frozenset[str]) -> None:
    if any(_canonical_url(item["url"]) in manual_exclusions for item in feed["items"]):
        raise ContractError("personal feed contains a manually excluded URL")


def _legacy_feed_fingerprint(item: dict[str, Any]) -> str:
    """Create a deterministic v3 migration fingerprint for a v1 feed item.

    v1 public feeds predate presentation fingerprints.  This value marks the
    exact legacy item that was migrated; it is not a claim that source text was
    re-fetched or revalidated.
    """
    canonical = json.dumps(
        {
            key: item[key]
            for key in ("title", "url", "publishedDate", "updatedDate", "firstObservedAt", "lastObservedAt", "matchEvidence")
        },
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def migrate_state_v2_to_v3(
    state: dict[str, Any],
    config: dict[str, Any],
    *,
    generator_revision: str = DEFAULT_PRESENTATION_GENERATOR_REVISION,
) -> dict[str, Any]:
    """Return a one-way v2/v1 state migration without inventing translations.

    Existing Japanese v1 presentation text is deliberately discarded.  PR 2
    will generate both locales from source-language inputs; carrying legacy
    Japanese text into an English-canonical contract would reverse-translate
    and silently change its provenance.
    """
    if state.get("schemaVersion") not in {LEGACY_STATE_SCHEMA_VERSION, STATE_SCHEMA_VERSION}:
        raise ContractError("state migration accepts only Personal Feed state v1 or v2")
    validate_state(state, config)
    revision = _expect_identifier(generator_revision, "generator_revision")
    sources: dict[str, dict[str, Any]] = {}
    for source_id, source_state in state["sources"].items():
        records: dict[str, dict[str, Any]] = {}
        for key, record in source_state["items"].items():
            records[key] = {
                field: record[field]
                for field in ("url", "title", "publishedDate", "updatedDate", "matchEvidence", "fingerprint", "firstObservedAt", "lastObservedAt")
            }
            records[key]["presentation"] = _missing_bilingual_presentation(record["fingerprint"], revision)
        # v1/v2 stored no relevance revision.  Preserve that fact rather than
        # pretending its entries were evaluated with a newer rule.  A source
        # whose config revision changed is therefore required to be reseeded.
        sources[source_id] = {"relevanceRevision": LEGACY_RELEVANCE_REVISION, "items": records}
    migrated = {"schemaVersion": STATE_V3_SCHEMA_VERSION, "updatedAt": state["updatedAt"], "sources": sources}
    validate_state(migrated, config)
    return migrated


def migrate_state_v3_to_v4(state: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Add explicit lanes without inventing source prose for retained records."""
    if state.get("schemaVersion") != STATE_V3_SCHEMA_VERSION:
        raise ContractError("state lane migration accepts only Personal Feed state v3")
    validate_state(state, config)
    sources_by_id = {source["id"]: source for source in _all_sources(config)}
    sources: dict[str, dict[str, Any]] = {}
    for source_id, source_state in state["sources"].items():
        source = sources_by_id[source_id]
        records: dict[str, dict[str, Any]] = {}
        for key, record in source_state["items"].items():
            publication_status, lane_evidence = _classify_publication(source, {"title": record["title"], "matchEvidence": record["matchEvidence"]})
            lane = "watch" if publication_status == PUBLICATION_INCLUDED else "drop"
            records[key] = {
                **record,
                "lane": lane,
                "laneEvidence": lane_evidence,
            }
        sources[source_id] = {"relevanceRevision": source_state["relevanceRevision"], "items": records}
    retry_queue = _migrate_presentation_retry_queue(state.get("presentationRetryQueue"))
    retry_queue["entries"] = [
        entry
        for entry in retry_queue["entries"]
        if sources.get(entry["sourceId"], {"items": {}})["items"].get(entry["itemKey"], {}).get("lane") in {"action", "watch"}
    ]
    migrated = {
        "schemaVersion": STATE_V4_SCHEMA_VERSION,
        "updatedAt": state["updatedAt"],
        "sources": sources,
        "presentationRetryQueue": retry_queue,
    }
    validate_state(migrated, config)
    return migrated


def migrate_state_v4_to_v5(state: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Replace public lane ranking with the internal included/drop contract."""
    if state.get("schemaVersion") != STATE_V4_SCHEMA_VERSION:
        raise ContractError("state publication migration accepts only Personal Feed state v4")
    validate_state(state, config)
    sources: dict[str, dict[str, Any]] = {}
    for source_id, source_state in state["sources"].items():
        records: dict[str, dict[str, Any]] = {}
        for key, record in source_state["items"].items():
            publication_status = PUBLICATION_INCLUDED if record["lane"] in {"action", "watch"} else "drop"
            records[key] = {
                field: record[field]
                for field in ("url", "title", "publishedDate", "updatedDate", "matchEvidence", "fingerprint", "firstObservedAt", "lastObservedAt", "presentation")
            }
            records[key]["publicationStatus"] = publication_status
            records[key]["publicationEvidence"] = record["laneEvidence"]
        sources[source_id] = {"relevanceRevision": source_state["relevanceRevision"], "items": records}
    retry_queue = _migrate_presentation_retry_queue(state.get("presentationRetryQueue"))
    retry_queue["entries"] = [
        entry
        for entry in retry_queue["entries"]
        if sources.get(entry["sourceId"], {"items": {}})["items"].get(entry["itemKey"], {}).get("publicationStatus") == PUBLICATION_INCLUDED
    ]
    migrated = {
        "schemaVersion": STATE_V5_SCHEMA_VERSION,
        "updatedAt": state["updatedAt"],
        "sources": sources,
        "presentationRetryQueue": retry_queue,
    }
    validate_state(migrated, config)
    return migrated


def migrate_feed_v2_to_v3(
    feed: dict[str, Any],
    config: dict[str, Any],
    *,
    generator_revision: str = DEFAULT_PRESENTATION_GENERATOR_REVISION,
) -> dict[str, Any]:
    """Return a one-way v2/v1 public-feed migration with bilingual missing values."""
    if feed.get("schemaVersion") not in {LEGACY_FEED_SCHEMA_VERSION, FEED_SCHEMA_VERSION}:
        raise ContractError("feed migration accepts only Personal Feed feed v1 or v2")
    validate_feed(feed, config)
    revision = _expect_identifier(generator_revision, "generator_revision")
    active_discovered_ids = {
        item["sourceId"]
        for item in feed["items"]
        if item["sourceId"] in {source["id"] for source in config["discoveredSources"]}
    }
    sources_by_id = {source["id"]: source for source in _all_sources(config)}
    migrated_items: list[dict[str, Any]] = []
    for item in feed["items"]:
        source = sources_by_id[item["sourceId"]]
        legacy_presentation = item.get("presentation")
        fingerprint = (
            legacy_presentation["sourceFingerprint"]
            if isinstance(legacy_presentation, dict) and isinstance(legacy_presentation.get("sourceFingerprint"), str)
            else _legacy_feed_fingerprint(item)
        )
        migrated_items.append({
            key: item[key]
            for key in ("id", "sourceId", "title", "url", "publishedDate", "updatedDate", "firstObservedAt", "lastObservedAt", "matchEvidence")
        } | {
            "platformIds": source["platformIds"],
            "presentation": _missing_bilingual_presentation_v2(fingerprint, revision),
        })
    migrated = {
        "schemaVersion": FEED_V3_SCHEMA_VERSION,
        "defaultLocale": "en",
        "availableLocales": list(SUPPORTED_LOCALES),
        "generatedAt": feed["generatedAt"],
        "sources": _source_descriptors_v3(config, active_discovered_ids),
        "items": migrated_items,
    }
    validate_feed(migrated, config)
    return migrated


def _validate_v3_sources(feed: dict[str, Any], config: dict[str, Any]) -> set[str]:
    if not isinstance(feed["sources"], list):
        raise ContractError("personal feed sources must be an array")
    direct_descriptors = _source_descriptors_v3(config)
    optional_descriptors = [_source_descriptor_v3(source) for source in config["discoveredSources"]]
    if feed["sources"][:len(direct_descriptors)] != direct_descriptors:
        raise ContractError("personal feed v3 direct sources must exactly match configured descriptors")
    configured_optional = {value["id"]: value for value in optional_descriptors}
    seen_optional: list[str] = []
    for descriptor in feed["sources"][len(direct_descriptors):]:
        if not isinstance(descriptor, dict) or descriptor.get("id") not in configured_optional:
            raise ContractError("personal feed v3 has an unknown discovered source descriptor")
        if descriptor != configured_optional[descriptor["id"]] or descriptor["id"] in seen_optional:
            raise ContractError("personal feed v3 discovered source descriptor must match its configuration")
        seen_optional.append(descriptor["id"])
    expected_optional_order = [source["id"] for source in config["discoveredSources"] if source["id"] in seen_optional]
    if seen_optional != expected_optional_order:
        raise ContractError("personal feed v3 discovered source descriptors must keep configured order")
    return {descriptor["id"] for descriptor in feed["sources"]}


def _validate_feed_v3(payload: Any, config: dict[str, Any]) -> dict[str, Any]:
    validate_v3_json_schema(payload)
    feed = _expect_keys(payload, {"schemaVersion", "defaultLocale", "availableLocales", "generatedAt", "sources", "items"}, "personal feed v3")
    if feed["schemaVersion"] != FEED_V3_SCHEMA_VERSION:
        raise ContractError(f"personal feed v3 schemaVersion must be {FEED_V3_SCHEMA_VERSION}")
    if feed["defaultLocale"] != "en" or feed["availableLocales"] != list(SUPPORTED_LOCALES):
        raise ContractError("personal feed v3 locales must be default en with en and ja overlays")
    _timestamp(feed["generatedAt"], "personal feed v3.generatedAt", nullable=True)
    descriptor_ids = _validate_v3_sources(feed, config)
    if not isinstance(feed["items"], list) or len(feed["items"]) > config["policies"]["maxPublishedItems"]:
        raise ContractError("personal feed v3 items exceed configured limit")
    known_sources = {source["id"]: source for source in _all_sources(config)}
    ids: set[str] = set()
    for index, item in enumerate(feed["items"]):
        entry = _expect_keys(
            item,
            {"id", "sourceId", "title", "url", "publishedDate", "updatedDate", "firstObservedAt", "lastObservedAt", "platformIds", "matchEvidence", "presentation"},
            f"personal feed v3.items[{index}]",
        )
        item_id = _expect_identifier(entry["id"], f"personal feed v3.items[{index}].id")
        if item_id in ids:
            raise ContractError("personal feed v3 item IDs must be unique")
        ids.add(item_id)
        source = known_sources.get(entry["sourceId"])
        if source is None or entry["sourceId"] not in descriptor_ids:
            raise ContractError("personal feed v3 item references an unavailable source")
        _text(entry["title"], "personal feed v3 item.title")
        url = _expect_https_url(entry["url"], "personal feed v3 item.url")
        if urlsplit(url).hostname not in source["transport"]["allowedContentHosts"]:
            raise ContractError("personal feed v3 item URL must stay on its configured content host")
        _date(entry["publishedDate"], "personal feed v3 item.publishedDate", nullable=True)
        _date(entry["updatedDate"], "personal feed v3 item.updatedDate", nullable=True)
        _timestamp(entry["firstObservedAt"], "personal feed v3 item.firstObservedAt")
        _timestamp(entry["lastObservedAt"], "personal feed v3 item.lastObservedAt")
        if entry["platformIds"] != source["platformIds"]:
            raise ContractError("personal feed v3 item platformIds must match its source")
        if not isinstance(entry["matchEvidence"], list) or not all(isinstance(value, str) for value in entry["matchEvidence"]):
            raise ContractError("personal feed v3 item.matchEvidence must be a string array")
        _validate_bilingual_presentation(entry["presentation"], None, f"personal feed v3.items[{index}].presentation")
    return feed


def _validate_feed_v4(payload: Any, config: dict[str, Any]) -> dict[str, Any]:
    validate_v4_json_schema(payload)
    feed = _expect_keys(payload, {"schemaVersion", "defaultLocale", "availableLocales", "generatedAt", "sources", "items"}, "personal feed v4")
    if feed["schemaVersion"] != FEED_V4_SCHEMA_VERSION:
        raise ContractError(f"personal feed v4 schemaVersion must be {FEED_V4_SCHEMA_VERSION}")
    if feed["defaultLocale"] != "en" or feed["availableLocales"] != list(SUPPORTED_LOCALES):
        raise ContractError("personal feed v4 locales must be default en with en and ja overlays")
    _timestamp(feed["generatedAt"], "personal feed v4.generatedAt", nullable=True)
    descriptor_ids = _validate_v3_sources(feed, config)
    if not isinstance(feed["items"], list) or len(feed["items"]) > config["policies"]["maxPublishedItems"]:
        raise ContractError("personal feed v4 items exceed configured limit")
    known_sources = {source["id"]: source for source in _all_sources(config)}
    ids: set[str] = set()
    for index, item in enumerate(feed["items"]):
        entry = _expect_keys(
            item,
            {"id", "sourceId", "title", "url", "publishedDate", "updatedDate", "firstObservedAt", "lastObservedAt", "platformIds", "matchEvidence", "lane", "laneEvidence", "presentation"},
            f"personal feed v4.items[{index}]",
        )
        item_id = _expect_identifier(entry["id"], f"personal feed v4.items[{index}].id")
        if item_id in ids:
            raise ContractError("personal feed v4 item IDs must be unique")
        ids.add(item_id)
        source = known_sources.get(entry["sourceId"])
        if source is None or entry["sourceId"] not in descriptor_ids:
            raise ContractError("personal feed v4 item references an unavailable source")
        _text(entry["title"], "personal feed v4 item.title")
        url = _expect_https_url(entry["url"], "personal feed v4 item.url")
        if urlsplit(url).hostname not in source["transport"]["allowedContentHosts"]:
            raise ContractError("personal feed v4 item URL must stay on its configured content host")
        _date(entry["publishedDate"], "personal feed v4 item.publishedDate", nullable=True)
        _date(entry["updatedDate"], "personal feed v4 item.updatedDate", nullable=True)
        _timestamp(entry["firstObservedAt"], "personal feed v4 item.firstObservedAt")
        _timestamp(entry["lastObservedAt"], "personal feed v4 item.lastObservedAt")
        if entry["platformIds"] != source["platformIds"]:
            raise ContractError("personal feed v4 item platformIds must match its source")
        if not isinstance(entry["matchEvidence"], list) or not all(isinstance(value, str) for value in entry["matchEvidence"]):
            raise ContractError("personal feed v4 item.matchEvidence must be a string array")
        if entry["lane"] not in LEGACY_PUBLIC_LANES:
            raise ContractError("personal feed v4 public item lane must be action or watch")
        if not isinstance(entry["laneEvidence"], list) or not entry["laneEvidence"] or not all(isinstance(value, str) and value for value in entry["laneEvidence"]):
            raise ContractError("personal feed v4 item.laneEvidence must be a non-empty string array")
        _validate_bilingual_presentation(entry["presentation"], None, f"personal feed v4.items[{index}].presentation")
    return feed


def _validate_feed_v5(payload: Any, config: dict[str, Any]) -> dict[str, Any]:
    validate_v5_json_schema(payload)
    feed = _expect_keys(payload, {"schemaVersion", "defaultLocale", "availableLocales", "generatedAt", "sources", "items"}, "personal feed v5")
    if feed["schemaVersion"] != FEED_V5_SCHEMA_VERSION:
        raise ContractError(f"personal feed v5 schemaVersion must be {FEED_V5_SCHEMA_VERSION}")
    if feed["defaultLocale"] != "en" or feed["availableLocales"] != list(SUPPORTED_LOCALES):
        raise ContractError("personal feed v5 locales must be default en with en and ja overlays")
    _timestamp(feed["generatedAt"], "personal feed v5.generatedAt", nullable=True)
    descriptor_ids = _validate_v3_sources(feed, config)
    if not isinstance(feed["items"], list):
        raise ContractError("personal feed v5 items must be a list")
    known_sources = {source["id"]: source for source in _all_sources(config)}
    ids: set[str] = set()
    for index, item in enumerate(feed["items"]):
        entry = _expect_keys(
            item,
            {"id", "sourceId", "title", "url", "publishedDate", "updatedDate", "firstObservedAt", "lastObservedAt", "platformIds", "matchEvidence", "presentation"} | ({"officialReferences"} if "officialReferences" in item else set()),
            f"personal feed v5.items[{index}]",
        )
        item_id = _expect_identifier(entry["id"], f"personal feed v5.items[{index}].id")
        if item_id in ids:
            raise ContractError("personal feed v5 item IDs must be unique")
        ids.add(item_id)
        source = known_sources.get(entry["sourceId"])
        if source is None or entry["sourceId"] not in descriptor_ids:
            raise ContractError("personal feed v5 item references an unavailable source")
        _text(entry["title"], "personal feed v5 item.title")
        url = _expect_https_url(entry["url"], "personal feed v5 item.url")
        if urlsplit(url).hostname not in source["transport"]["allowedContentHosts"]:
            raise ContractError("personal feed v5 item URL must stay on its configured content host")
        _date(entry["publishedDate"], "personal feed v5 item.publishedDate", nullable=True)
        _date(entry["updatedDate"], "personal feed v5 item.updatedDate", nullable=True)
        _timestamp(entry["firstObservedAt"], "personal feed v5 item.firstObservedAt")
        _timestamp(entry["lastObservedAt"], "personal feed v5 item.lastObservedAt")
        if entry["platformIds"] != source["platformIds"]:
            raise ContractError("personal feed v5 item platformIds must match its source")
        if not isinstance(entry["matchEvidence"], list) or not all(isinstance(value, str) for value in entry["matchEvidence"]):
            raise ContractError("personal feed v5 item.matchEvidence must be a string array")
        _validate_bilingual_presentation(entry["presentation"], None, f"personal feed v5.items[{index}].presentation")
        if "officialReferences" in entry:
            if source["classification"] != "unofficial":
                raise ContractError("official references require an unofficial source")
            _validate_official_references(entry["officialReferences"], f"personal feed v5.items[{index}].officialReferences")
    for item in feed["items"][config["policies"]["maxPublishedItems"]:]:
        if (known_sources[item["sourceId"]]["classification"] != "official"
                or not feed["generatedAt"]
                or not official_archive_date(item, date.fromisoformat(feed["generatedAt"][:10]))):
            raise ContractError("only dated official updates may exceed the normal limit")
    return feed


def validate_feed(payload: Any, config: dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload, dict) and payload.get("schemaVersion") == FEED_V5_SCHEMA_VERSION:
        return _validate_feed_v5(payload, config)
    if isinstance(payload, dict) and payload.get("schemaVersion") == FEED_V4_SCHEMA_VERSION:
        return _validate_feed_v4(payload, config)
    if isinstance(payload, dict) and payload.get("schemaVersion") == FEED_V3_SCHEMA_VERSION:
        return _validate_feed_v3(payload, config)
    feed = _expect_keys(payload, {"schemaVersion", "generatedAt", "sources", "items"}, "personal feed")
    if feed["schemaVersion"] not in {LEGACY_FEED_SCHEMA_VERSION, FEED_SCHEMA_VERSION}:
        raise ContractError(f"personal feed schemaVersion must be {LEGACY_FEED_SCHEMA_VERSION} or {FEED_SCHEMA_VERSION}")
    _timestamp(feed["generatedAt"], "personal feed.generatedAt", nullable=True)
    if not isinstance(feed["sources"], list):
        raise ContractError("personal feed sources must be an array")
    direct_descriptors = _source_descriptors(config)
    optional_descriptors = [_source_descriptor(source) for source in config["discoveredSources"]]
    if feed["sources"][:len(direct_descriptors)] != direct_descriptors:
        raise ContractError("personal feed direct sources must exactly match configured descriptors")
    configured_optional = {value["id"]: value for value in optional_descriptors}
    seen_optional: list[str] = []
    for descriptor in feed["sources"][len(direct_descriptors):]:
        if not isinstance(descriptor, dict) or descriptor.get("id") not in configured_optional:
            raise ContractError("personal feed has an unknown discovered source descriptor")
        if descriptor != configured_optional[descriptor["id"]] or descriptor["id"] in seen_optional:
            raise ContractError("personal feed discovered source descriptor must match its configuration")
        seen_optional.append(descriptor["id"])
    expected_optional_order = [source["id"] for source in config["discoveredSources"] if source["id"] in seen_optional]
    if seen_optional != expected_optional_order:
        raise ContractError("personal feed discovered source descriptors must keep configured order")
    if not isinstance(feed["items"], list) or len(feed["items"]) > config["policies"]["maxPublishedItems"]:
        raise ContractError("personal feed items exceed configured limit")
    known_sources = {source["id"]: source for source in _all_sources(config)}
    descriptor_ids = {descriptor["id"] for descriptor in feed["sources"]}
    ids: set[str] = set()
    for index, item in enumerate(feed["items"]):
        expected = {"id", "sourceId", "title", "url", "publishedDate", "updatedDate", "firstObservedAt", "lastObservedAt", "platforms", "matchEvidence"}
        if feed["schemaVersion"] == FEED_SCHEMA_VERSION:
            expected.add("presentation")
        entry = _expect_keys(item, expected, f"personal feed.items[{index}]")
        item_id = _expect_identifier(entry["id"], f"personal feed.items[{index}].id")
        if item_id in ids:
            raise ContractError("personal feed item IDs must be unique")
        ids.add(item_id)
        source = known_sources.get(entry["sourceId"])
        if source is None:
            raise ContractError("personal feed item references an unknown source")
        if entry["sourceId"] not in descriptor_ids:
            raise ContractError("personal feed item source must have a descriptor")
        _text(entry["title"], "personal feed item.title")
        url = _expect_https_url(entry["url"], "personal feed item.url")
        if urlsplit(url).hostname not in source["transport"]["allowedContentHosts"]:
            raise ContractError("personal feed item URL must stay on its configured content host")
        _date(entry["publishedDate"], "personal feed item.publishedDate", nullable=True)
        _date(entry["updatedDate"], "personal feed item.updatedDate", nullable=True)
        _timestamp(entry["firstObservedAt"], "personal feed item.firstObservedAt")
        _timestamp(entry["lastObservedAt"], "personal feed item.lastObservedAt")
        if entry["platforms"] != source["platforms"]:
            raise ContractError("personal feed item platforms must match its source")
        if not isinstance(entry["matchEvidence"], list) or not all(isinstance(value, str) for value in entry["matchEvidence"]):
            raise ContractError("personal feed item.matchEvidence must be a string array")
        if feed["schemaVersion"] == FEED_SCHEMA_VERSION:
            _validate_presentation(
                entry["presentation"],
                None,
                f"personal feed.items[{index}].presentation",
                config["policies"]["bilingualPresentation"],
            )
    return feed


def _pending_presentation(fingerprint: str) -> dict[str, Any]:
    return {
        "schemaVersion": PRESENTATION_SCHEMA_VERSION,
        "status": "pending",
        "shortHeadlineJa": None,
        "summaryJa": None,
        "sourceFingerprint": fingerprint,
        "generatedAt": None,
    }


def _presentation_from_environment(timeout: float) -> Callable[[str, str, dict[str, Any]], dict[str, str]] | None:
    setting = os.environ.get("META_ADS_PERSONAL_FEED_JA_ENABLED", "").strip().lower() or "true"
    if setting not in {"true", "false"}:
        raise ContractError("META_ADS_PERSONAL_FEED_JA_ENABLED must be true, false, or unset")
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if setting == "false" or not api_key:
        return None
    model = os.environ.get("META_ADS_PERSONAL_FEED_GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"

    def present(title: str, source_context: str, policy: dict[str, Any]) -> dict[str, str]:
        return request_presentation(
            api_key=api_key,
            model=model,
            title=title,
            source_context=source_context[:policy["maxInputChars"]],
            short_headline_max_chars=policy["shortHeadlineMaxChars"],
            summary_max_chars=policy["summaryMaxChars"],
            timeout=timeout,
        )

    return present


def _locale_presentation_from_environment(
    timeout: float,
) -> Callable[[str, str, dict[str, Any], str], dict[str, str]] | None:
    """Return an independent two-field presenter for one locale."""
    setting = os.environ.get("META_ADS_PERSONAL_FEED_JA_ENABLED", "").strip().lower() or "true"
    if setting not in {"true", "false"}:
        raise ContractError("META_ADS_PERSONAL_FEED_JA_ENABLED must be true, false, or unset")
    provider = os.environ.get("META_ADS_PERSONAL_FEED_PRESENTATION_PROVIDER", "groq").strip().lower()
    if provider not in {"groq", "openai"}:
        raise ContractError("META_ADS_PERSONAL_FEED_PRESENTATION_PROVIDER must be groq or openai")
    api_key = os.environ.get("OPENAI_API_KEY" if provider == "openai" else "GROQ_API_KEY", "").strip()
    if setting == "false" or not api_key:
        return None
    model = os.environ.get("META_ADS_PERSONAL_FEED_GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"
    next_request_at = 0.0

    def present(title: str, source_context: str, policy: dict[str, Any], locale: str) -> dict[str, str]:
        nonlocal next_request_at
        if locale not in SUPPORTED_LOCALES:
            raise PresentationError("response_invalid_shape")
        delay = max(0.0, next_request_at - time.monotonic())
        if delay:
            time.sleep(delay)
        try:
            if provider == "openai":
                return PresentationOutput(request_openai_locale_presentation(
                    api_key=api_key,
                    title=title,
                    source_context=source_context[:policy["maxInputChars"]],
                    locale=locale,
                    short_headline_max_chars=policy["shortHeadlineMaxChars"],
                    summary_max_chars=policy["summaryMaxChars"],
                    timeout=timeout,
                ), "strict_json_schema")
            try:
                if locale == "en":
                    return PresentationOutput(request_english_presentation_strict(
                        api_key=api_key,
                        model=model,
                        title=title,
                        source_context=source_context[:policy["maxInputChars"]],
                        short_headline_max_chars=policy["shortHeadlineMaxChars"],
                        summary_max_chars=policy["summaryMaxChars"],
                        timeout=timeout,
                        max_attempts=policy["maxAttempts"],
                        max_retry_delay_seconds=policy["maxRetryDelaySeconds"],
                    ), "strict_json_schema")
                return PresentationOutput(request_presentation(
                    api_key=api_key,
                    model=model,
                    title=title,
                    source_context=source_context[:policy["maxInputChars"]],
                    short_headline_max_chars=policy["shortHeadlineMaxChars"],
                    summary_max_chars=policy["summaryMaxChars"],
                    timeout=timeout,
                    max_attempts=policy["maxAttempts"],
                    max_retry_delay_seconds=policy["maxRetryDelaySeconds"],
                ), "strict_json_schema")
            except PresentationError as error:
                if error.provider_error_code != "json_validate_failed":
                    raise
                # Strict Mode remains the default. Only Groq's known schema
                # rejection gets one response_format-free, locally parsed try.
                return PresentationOutput(request_plaintext_presentation(
                    api_key=api_key,
                    model=model,
                    title=title,
                    source_context=source_context[:policy["maxInputChars"]],
                    short_headline_max_chars=policy["shortHeadlineMaxChars"],
                    summary_max_chars=policy["summaryMaxChars"],
                    timeout=timeout,
                    locale=locale,
                ), "plaintext_fallback")
        finally:
            next_request_at = time.monotonic() + policy["minRequestIntervalSeconds"]

    return present


def _presentation_request_limit(value: int | None, policy: dict[str, Any]) -> int:
    maximum = policy["maxRequestsPerRun"]
    if value is None:
        return maximum
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        raise ContractError(f"presentation request limit must be an integer from 1 to {maximum}")
    return value


def _presentation_stats(
    config: dict[str, Any],
    renderer_enabled: bool,
    request_limit: int,
    policy: dict[str, Any],
) -> dict[str, Any]:
    return {
        "rendererEnabled": renderer_enabled,
        "requestLimit": request_limit,
        "minRequestIntervalSeconds": policy["minRequestIntervalSeconds"],
        "maxAttempts": policy["maxAttempts"],
        "eligible": 0,
        "attempted": 0,
        "localeAttempted": 0,
        "generated": 0,
        "localeGenerated": 0,
        "failed": 0,
        "localeFailed": 0,
        "fallbackAttempts": 0,
        "fallbackGeneratedLocales": 0,
        "fallbackFailedLocales": 0,
        "deferred": 0,
        "retryDeferred": 0,
        "retryQuarantined": 0,
        "retryReleasedJsonValidateFailed": 0,
        "retryReleasedLegacyHttp400": 0,
        "failureReasons": {},
        "failureAttemptCounts": {},
        "fallbackFailureReasons": {},
        "providerErrorTypes": {},
        "providerErrorCodes": {},
        "rateLimitDiagnostics": [],
        "generationPaths": {path: 0 for path in sorted(PRESENTATION_PATHS)},
        "sources": {
            source["id"]: {
                "eligible": 0,
                "attempted": 0,
                "localeAttempted": 0,
                "generated": 0,
                "localeGenerated": 0,
                "failed": 0,
                "localeFailed": 0,
                "fallbackAttempts": 0,
                "fallbackGeneratedLocales": 0,
                "fallbackFailedLocales": 0,
                "retryDeferred": 0,
                "retryQuarantined": 0,
                "retryReleasedJsonValidateFailed": 0,
                "retryReleasedLegacyHttp400": 0,
                "failureReasons": {},
                "failureAttemptCounts": {},
                "fallbackFailureReasons": {},
                "providerErrorTypes": {},
                "providerErrorCodes": {},
                "generationPaths": {path: 0 for path in sorted(PRESENTATION_PATHS)},
            }
            for source in _all_sources(config)
        },
    }


def _source_pipeline_stats(config: dict[str, Any]) -> dict[str, Any]:
    direct_ids = {source["id"] for source in config["sources"]}
    return {
        "parserVersion": PARSER_VERSION,
        "sources": {
            source["id"]: {
                "mode": "direct" if source["id"] in direct_ids else "discovered_official",
                "fetchEnabled": source.get("fetchEnabled", True),
                "fetched": False,
                "isolatedFailure": False,
                "responseBytes": 0,
                "parsedItems": 0,
                "validItems": 0,
                "matchedItems": 0,
                "excludedItems": 0,
                "freshnessExcludedItems": 0,
                "relevanceExcludedItems": 0,
                "retainedItems": 0,
                "carriedForwardItems": 0,
                "matchGroupMatches": [0 for _group in source.get("match", {}).get("groups", [])],
                "discoveredLinks": 0,
                "attemptedLinks": 0,
                "rejectedLinks": 0,
                "deferredLinks": 0,
                "articlePagesAttempted": 0,
                "articlePagesFetched": 0,
                "articlePagesRejected": 0,
                "articlePagesDeferred": 0,
                "articlePageDiscoveredLinks": 0,
            }
            for source in _all_sources(config)
        },
    }


def _write_presentation_stats(target: dict[str, Any] | None, value: dict[str, Any]) -> None:
    if target is not None:
        target.clear()
        target.update(value)


def _write_source_pipeline_stats(target: dict[str, Any] | None, value: dict[str, Any]) -> None:
    if target is not None:
        target.clear()
        target.update(value)


def _record_generation_path(stats: dict[str, Any], source_id: str, value: dict[str, str]) -> None:
    path = _presentation_path(value)
    stats["generationPaths"][path] += 1
    stats["sources"][source_id]["generationPaths"][path] += 1


def _presentation_failure_code(error: Exception) -> str:
    if isinstance(error, PresentationError):
        return error.code
    if isinstance(error, KeyError):
        return "response_invalid_shape"
    if isinstance(error, OSError):
        return "network_error"
    if isinstance(error, ValueError):
        return "response_invalid_shape"
    return "unknown"


def _record_presentation_failure(
    stats: dict[str, Any],
    source_id: str,
    code: str,
    error: Exception | None = None,
) -> None:
    stats["failureReasons"][code] = stats["failureReasons"].get(code, 0) + 1
    source_reasons = stats["sources"][source_id]["failureReasons"]
    source_reasons[code] = source_reasons.get(code, 0) + 1
    attempts = error.attempts if isinstance(error, PresentationError) else 1
    if not isinstance(attempts, int) or isinstance(attempts, bool) or not 1 <= attempts <= 3:
        attempts = 1
    attempt_key = f"{code}:{attempts}"
    stats["failureAttemptCounts"][attempt_key] = stats["failureAttemptCounts"].get(attempt_key, 0) + 1
    source_attempts = stats["sources"][source_id]["failureAttemptCounts"]
    source_attempts[attempt_key] = source_attempts.get(attempt_key, 0) + 1
    provider_error_type = error.provider_error_type if isinstance(error, PresentationError) else None
    provider_error_code = _provider_error_code(error)
    if provider_error_type:
        stats["providerErrorTypes"][provider_error_type] = stats["providerErrorTypes"].get(provider_error_type, 0) + 1
        source_types = stats["sources"][source_id]["providerErrorTypes"]
        source_types[provider_error_type] = source_types.get(provider_error_type, 0) + 1
    if provider_error_code:
        stats["providerErrorCodes"][provider_error_code] = stats["providerErrorCodes"].get(provider_error_code, 0) + 1
        source_codes = stats["sources"][source_id]["providerErrorCodes"]
        source_codes[provider_error_code] = source_codes.get(provider_error_code, 0) + 1
    rate_limit_headers = error.rate_limit_headers if isinstance(error, PresentationError) else None
    if code in {"rate_limited_429", "http_server_error"} and isinstance(rate_limit_headers, dict) and rate_limit_headers:
        stats["rateLimitDiagnostics"].append(
            {
                "sourceId": source_id,
                "code": code,
                "attempts": attempts,
                "retryAfter": rate_limit_headers.get("retry_after"),
                "remainingTokens": rate_limit_headers.get("remaining_tokens"),
                "resetTokens": rate_limit_headers.get("reset_tokens"),
            }
        )


def _record_fallback_failure(
    stats: dict[str, Any],
    source_id: str,
    locale: str,
    code: str,
) -> None:
    key = f"{locale}:{code}"
    stats["fallbackFailureReasons"][key] = stats["fallbackFailureReasons"].get(key, 0) + 1
    source_reasons = stats["sources"][source_id]["fallbackFailureReasons"]
    source_reasons[key] = source_reasons.get(key, 0) + 1


def _print_presentation_stats(stats: dict[str, Any]) -> None:
    enabled = "true" if stats["rendererEnabled"] else "false"
    print(
        "PRESENTATION: "
        f"renderer_enabled={enabled} eligible={stats['eligible']} limit={stats['requestLimit']} "
        f"min_interval_seconds={stats['minRequestIntervalSeconds']} max_attempts={stats['maxAttempts']} "
        f"attempted={stats['attempted']} locale_attempted={stats['localeAttempted']} "
        f"generated={stats['generated']} locale_generated={stats['localeGenerated']} "
        f"failed={stats['failed']} locale_failed={stats['localeFailed']} "
        f"deferred={stats['deferred']} fallback_attempts={stats['fallbackAttempts']} "
        f"fallback_generated_locales={stats['fallbackGeneratedLocales']} "
        f"fallback_failed_locales={stats['fallbackFailedLocales']} "
        f"retry_deferred={stats['retryDeferred']} retry_quarantined={stats['retryQuarantined']} "
        f"retry_released_json_validate_failed={stats['retryReleasedJsonValidateFailed']} "
        f"retry_released_legacy_http_400={stats['retryReleasedLegacyHttp400']}"
    )
    for source_id, counts in stats["sources"].items():
        print(
            "PRESENTATION_SOURCE: "
            f"id={source_id} eligible={counts['eligible']} attempted={counts['attempted']} "
            f"locale_attempted={counts['localeAttempted']} generated={counts['generated']} "
            f"locale_generated={counts['localeGenerated']} failed={counts['failed']} "
            f"locale_failed={counts['localeFailed']} "
            f"fallback_attempts={counts['fallbackAttempts']} "
            f"fallback_generated_locales={counts['fallbackGeneratedLocales']} "
            f"fallback_failed_locales={counts['fallbackFailedLocales']}"
            f" retry_deferred={counts['retryDeferred']} retry_quarantined={counts['retryQuarantined']}"
            f" retry_released_json_validate_failed={counts['retryReleasedJsonValidateFailed']}"
            f" retry_released_legacy_http_400={counts['retryReleasedLegacyHttp400']}"
        )
        for code, count in sorted(counts["failureReasons"].items()):
            print(f"PRESENTATION_SOURCE_FAILURE: id={source_id} code={code} count={count}")
        for key, count in sorted(counts["failureAttemptCounts"].items()):
            code, attempts = key.rsplit(":", 1)
            print(f"PRESENTATION_SOURCE_ATTEMPTS: id={source_id} code={code} attempts={attempts} count={count}")
        for key, count in sorted(counts["fallbackFailureReasons"].items()):
            locale, code = key.split(":", 1)
            print(f"PRESENTATION_SOURCE_FALLBACK_FAILURE: id={source_id} locale={locale} code={code} count={count}")
        for error_type, count in sorted(counts["providerErrorTypes"].items()):
            print(f"PRESENTATION_SOURCE_ERROR_TYPE: id={source_id} error_type={error_type} count={count}")
        for error_code, count in sorted(counts["providerErrorCodes"].items()):
            print(f"PRESENTATION_SOURCE_ERROR_CODE: id={source_id} error_code={error_code} count={count}")
        for path, count in sorted(counts["generationPaths"].items()):
            print(f"PRESENTATION_SOURCE_PATH: id={source_id} path={path} count={count}")
    for code, count in sorted(stats["failureReasons"].items()):
        print(f"PRESENTATION_FAILURE: code={code} count={count}")
    for key, count in sorted(stats["failureAttemptCounts"].items()):
        code, attempts = key.rsplit(":", 1)
        print(f"PRESENTATION_ATTEMPTS: code={code} attempts={attempts} count={count}")
    for key, count in sorted(stats["fallbackFailureReasons"].items()):
        locale, code = key.split(":", 1)
        print(f"PRESENTATION_FALLBACK_FAILURE: locale={locale} code={code} count={count}")
    for error_type, count in sorted(stats["providerErrorTypes"].items()):
        print(f"PRESENTATION_ERROR_TYPE: error_type={error_type} count={count}")
    for error_code, count in sorted(stats["providerErrorCodes"].items()):
        print(f"PRESENTATION_ERROR_CODE: error_code={error_code} count={count}")
    for diagnostic in stats["rateLimitDiagnostics"]:
        print(
            "PRESENTATION_RATE_LIMIT: "
            f"source_id={diagnostic['sourceId']} attempts={diagnostic['attempts']} "
            f"retry_after={diagnostic['retryAfter'] or 'unavailable'} "
            f"remaining_tokens={diagnostic['remainingTokens'] or 'unavailable'} "
            f"reset_tokens={diagnostic['resetTokens'] or 'unavailable'}"
        )
    for path, count in sorted(stats["generationPaths"].items()):
        print(f"PRESENTATION_PATH: path={path} count={count}")


def _print_source_pipeline_stats(stats: dict[str, Any]) -> None:
    for source_id, counts in stats["sources"].items():
        print(
            "SOURCE_PIPELINE: "
            f"id={source_id} mode={counts['mode']} parser_version={stats['parserVersion']} "
            f"fetch_enabled={'true' if counts['fetchEnabled'] else 'false'} "
            f"fetched={'true' if counts['fetched'] else 'false'} "
            f"isolated_failure={'true' if counts['isolatedFailure'] else 'false'} "
            f"response_bytes={counts['responseBytes']} parsed={counts['parsedItems']} valid={counts['validItems']} "
            f"matched={counts['matchedItems']} expired={counts['freshnessExcludedItems']} "
            f"relevance_excluded={counts['relevanceExcludedItems']} excluded={counts['excludedItems']} "
            f"carried_forward={counts['carriedForwardItems']} retained={counts['retainedItems']} "
            f"discovered_links={counts['discoveredLinks']} attempted_links={counts['attemptedLinks']} "
            f"rejected_links={counts['rejectedLinks']} deferred_links={counts['deferredLinks']} "
            f"article_pages_attempted={counts['articlePagesAttempted']} "
            f"article_pages_fetched={counts['articlePagesFetched']} "
            f"article_pages_rejected={counts['articlePagesRejected']} "
            f"article_pages_deferred={counts['articlePagesDeferred']} "
            f"article_page_links={counts['articlePageDiscoveredLinks']}"
        )
        for index, count in enumerate(counts["matchGroupMatches"], start=1):
            print(f"SOURCE_MATCH_GROUP: id={source_id} group={index} matched={count}")


def _machine_bilingual_presentation(
    fingerprint: str,
    generated: dict[str, Any],
    generated_at: str,
    generator_revision: str = DEFAULT_PRESENTATION_GENERATOR_REVISION,
) -> dict[str, Any]:
    """Build field-level cache entries from a legacy four-field response."""
    presentation = _missing_bilingual_presentation(fingerprint, generator_revision)
    presentation = _merge_locale_presentation(presentation, fingerprint, "en", generated, generated_at, generator_revision)
    return _merge_locale_presentation(presentation, fingerprint, "ja", generated, generated_at, generator_revision)


def _partial_bilingual_presentation(
    fingerprint: str,
    generated: dict[str, Any],
    generated_at: str,
    generator_revision: str = DEFAULT_PRESENTATION_GENERATOR_REVISION,
) -> dict[str, Any]:
    """Build a field-level entry when a legacy fallback generated full locales."""
    presentation = _missing_bilingual_presentation(fingerprint, generator_revision)
    for locale, keys in {"en": ("shortHeadlineEn", "summaryEn"), "ja": ("shortHeadlineJa", "summaryJa")}.items():
        if all(isinstance(generated.get(key), str) for key in keys):
            presentation = _merge_locale_presentation(presentation, fingerprint, locale, generated, generated_at, generator_revision)
    return presentation


def _pending_presentation_locales(presentation: dict[str, Any]) -> list[str]:
    """Return locales with at least one missing field."""
    return [
        locale
        for locale in SUPPORTED_LOCALES
        if any(presentation["locales"][locale]["fields"][field]["status"] == "missing" for field in PRESENTATION_FIELDS)
    ]


def _locale_presentation_complete(presentation: dict[str, Any], locale: str) -> bool:
    return all(presentation["locales"][locale]["fields"][field]["status"] in {"machine", "reviewed"} for field in PRESENTATION_FIELDS)


def _merge_locale_presentation(
    existing: dict[str, Any],
    fingerprint: str,
    locale: str,
    generated: dict[str, Any],
    generated_at: str,
    generator_revision: str | None = None,
) -> dict[str, Any]:
    """Persist only missing fields for one locale, preserving completed fields."""
    if locale not in SUPPORTED_LOCALES:
        raise PresentationError("response_invalid_shape")
    presentation = copy.deepcopy(_migrate_bilingual_presentation_v2_to_v3(existing))
    revision = _expect_identifier(generator_revision or presentation["generatorRevision"], "generator_revision")
    if revision != presentation["generatorRevision"]:
        raise PresentationError("generator_revision_mismatch")
    presentation["schemaVersion"] = BILINGUAL_PRESENTATION_FIELDS_SCHEMA_VERSION
    presentation["sourceFingerprint"] = fingerprint
    presentation["generatorRevision"] = revision
    keys = ("shortHeadlineEn", "summaryEn") if locale == "en" else ("shortHeadlineJa", "summaryJa")
    maxima = {"shortHeadline": 240, "summary": 1600}
    target = presentation["locales"][locale]["fields"]
    updated = False
    input_hash = _sha256_text(fingerprint, revision) if locale == "en" else _sha256_text(
        presentation["locales"]["en"]["fields"]["shortHeadline"]["value"] or "missing",
        presentation["locales"]["en"]["fields"]["summary"]["value"] or "missing",
        revision,
    )
    for field, key in zip(PRESENTATION_FIELDS, keys):
        if target[field]["status"] != "missing":
            continue
        try:
            text = _text(generated[key], f"{locale} {field}")
        except (ContractError, KeyError) as error:
            raise PresentationError("response_invalid_shape") from error
        if len(text) > maxima[field]:
            raise PresentationError("short_headline_invalid" if field == "shortHeadline" else "summary_invalid")
        target[field] = _machine_presentation_field(text, input_hash, generated_at)
        updated = True
    if not updated:
        return presentation
    presentation["locales"][locale] = _locale_from_fields(target)
    if locale == "en":
        english = presentation["locales"]["en"]["fields"]
        japanese_hash = _sha256_text(english["shortHeadline"]["value"] or "missing", english["summary"]["value"] or "missing", revision)
        japanese = presentation["locales"]["ja"]["fields"]
        presentation["locales"]["ja"] = _locale_from_fields({
            field: _missing_presentation_field(japanese_hash) if japanese[field]["status"] == "missing" else japanese[field]
            for field in PRESENTATION_FIELDS
        })
    return presentation


def _reseed_source(config: dict[str, Any], value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    source_id = _expect_identifier(value.strip(), "reseed source ID")
    if source_id not in {source["id"] for source in _all_sources(config)}:
        raise ContractError("reseed source ID must name a configured source")
    if any(source["id"] == source_id and source.get("fetchEnabled") is False for source in config["sources"]):
        raise ContractError("cannot reseed a source while fetching is disabled")
    return source_id


def _assert_relevance_reseed(state: dict[str, Any], config: dict[str, Any], reseed_source_id: str | None) -> None:
    for source in _all_sources(config):
        source_state = state["sources"].get(source["id"])
        if source_state is None:
            continue
        if source_state["relevanceRevision"] != source["relevanceRevision"] and reseed_source_id != source["id"]:
            raise ContractError(
                f"personal feed source {source['id']} relevance revision changed; rerun with --reseed-source {source['id']}"
            )


def _refresh_engineering(
    source, saved, state, discovery_links, scanned_origins, fetch_body, timeout,
    jev_classifier, scan_date, generated_at, manual_exclusions, excluded, stats, *, reseed,
):
    """Update the isolated Engineering journal; leave other source routes untouched."""
    if saved is None:
        saved = {"entries": {}, "citations": {}}
        # Migration of previously verified citation memberships from v5 state.
        for origin_id in source["discovery"]["fromSourceIds"]:
            for key, record in state["sources"].get(origin_id, {"items": {}})["items"].items():
                urls = [url for value in record.get("officialReferences", []) if (url := _engineering_ref(value))]
                if urls:
                    saved["citations"].setdefault(origin_id, {})[key] = urls
    citations = saved["citations"]
    for origin_id in source["discovery"]["fromSourceIds"]:
        discovered = discovery_links.get(origin_id, {}).get(ENGINEERING_SOURCE_ID, {})
        records = citations.setdefault(origin_id, {})
        for key in scanned_origins.get(origin_id, {}):
            links, _ = discovered.get(key, ([], 0))
            if links:
                records[key] = links
            else:
                records.pop(key, None)
        for key in list(records):
            if _canonical_url(key) in manual_exclusions:
                del records[key]

    def fetch_engineering(url: str, xml: bool, remaining: float) -> str:
        expected = ["application/xml", "text/xml"] if xml else ["text/html"]
        body, mime = fetch_body({**source, "fetchUrl": url, "expectedContentTypes": expected}, min(timeout, remaining))
        if not isinstance(body, str) or (mime or "").split(";", 1)[0].strip().lower() not in expected:
            raise ContractError("Unexpected Engineering response type")
        byte_count = len(body.encode("utf-8"))
        if byte_count > source["transport"]["maxResponseBytes"]:
            raise ContractError("Engineering response exceeds its byte limit")
        stats["fetched"] = True
        stats["responseBytes"] += byte_count
        return body

    entries, articles, rejected, measured = run_engineering_queue(
        {} if reseed else saved["entries"], citations, fetch_engineering,
        lambda article: classify_engineering_relevance(article, jev_classifier),
        as_of=scan_date, generated_at=generated_at, excluded=excluded,
    )
    saved["entries"] = entries
    stats.update(measured)
    stats["parsedItems"] = measured["validItems"]
    stats["matchedItems"] = len(articles)
    promoted, evidence = [], {}
    for article, decision in articles:
        url = article.url
        published = article.published_date.isoformat()
        origins = [f"discovered-via:{origin_id}" for origin_id, records in citations.items() if any(url in refs for refs in records.values())]
        evidence[url] = decision.reason
        promoted.append({
            "key": url, "url": url, "title": article.title,
            "publishedDate": published, "updatedDate": None,
            "matchEvidence": origins or ["discovered-via:engineering-sitemap"],
            "sourceContext": article.description,
            "presentationContext": article.description,
            "presentationContextKind": "plain",
            "fingerprint": _fingerprint(url, article.title, published, article.description),
        })
    return saved, promoted, rejected, evidence


def collect(
    config: dict[str, Any],
    state: dict[str, Any],
    timeout: float,
    now: datetime,
    fetch_body: Callable[[dict[str, Any], float], tuple[str, str]] = bounded_request,
    present_item: Callable[[str, str, dict[str, Any]], dict[str, str]] | None = None,
    fallback_item: Callable[[str, str, dict[str, Any]], tuple[dict[str, str], dict[str, Exception]]] | None = None,
    *,
    locale_item: Callable[[str, str, dict[str, Any], str], dict[str, str]] | None = None,
    presentation_limit: int | None = None,
    presentation_stats: dict[str, Any] | None = None,
    source_pipeline_stats: dict[str, Any] | None = None,
    reseed_source_id: str | None = None,
    retry_failed: bool = False,
    retry_json_validate_failed: bool = False,
    retry_legacy_http_400: bool = False,
    jev_classifier: Callable[[dict[str, Any], dict[str, Any]], tuple[str, list[str]]] | None = None,
    jev_routing_stats: dict[str, Any] | None = None,
    manual_exclusions: frozenset[str] = frozenset(),
    article_page_discovery: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    validate_config(config)
    validate_state(state, config)
    if state["schemaVersion"] in {LEGACY_STATE_SCHEMA_VERSION, STATE_SCHEMA_VERSION}:
        state = migrate_state_v2_to_v3(state, config)
    if state["schemaVersion"] == STATE_V3_SCHEMA_VERSION:
        state = migrate_state_v3_to_v4(state, config)
    if state["schemaVersion"] == STATE_V4_SCHEMA_VERSION:
        state = migrate_state_v4_to_v5(state, config)
    state = _migrate_presentation_fields_in_state(state, config)
    retry_queue = _retry_queue_map(_migrate_presentation_retry_queue(state.get("presentationRetryQueue")))
    if retry_failed and (retry_json_validate_failed or retry_legacy_http_400):
        raise ContractError("retry-failed cannot be combined with targeted retry options")
    if retry_legacy_http_400 and not retry_json_validate_failed:
        raise ContractError("retry-legacy-http-400 requires retry-json-validate-failed")
    if retry_failed:
        retry_queue.clear()
    reseed_source_id = _reseed_source(config, reseed_source_id)
    _assert_relevance_reseed(state, config, reseed_source_id)
    generated_at = _now(now)
    history_cutoff = now.astimezone(timezone.utc) - timedelta(days=config["policies"]["historyRetentionDays"])
    presentation_policy = config["policies"]["bilingualPresentation"]
    request_limit = _presentation_request_limit(presentation_limit, presentation_policy)
    stats = _presentation_stats(config, present_item is not None or locale_item is not None, request_limit, presentation_policy)
    pipeline = _source_pipeline_stats(config)
    jev_enabled = jev_classifier is not None
    if retry_json_validate_failed:
        released_keys = _release_json_validate_failed_quarantine(retry_queue)
        stats["retryReleasedJsonValidateFailed"] = len(released_keys)
        for source_id, _item_key, _locale in released_keys:
            stats["sources"][source_id]["retryReleasedJsonValidateFailed"] += 1
    if retry_legacy_http_400:
        released_keys = _release_legacy_http_400_quarantine(retry_queue)
        stats["retryReleasedLegacyHttp400"] = len(released_keys)
        for source_id, _item_key, _locale in released_keys:
            stats["sources"][source_id]["retryReleasedLegacyHttp400"] += 1

    # First complete safe fetch, format validation and parsing. A configured
    # best-effort unofficial source may be isolated, preserving its prior
    # records, while all required sources still fail closed before publication.
    parsed_by_source: dict[str, list[dict[str, Any]]] = {}
    raw_by_source: dict[str, list[dict[str, Any]]] = {}
    rejected_by_source: dict[str, set[str]] = {}
    discovered_links_by_source: dict[str, dict[str, dict[str, tuple[list[str], int]]]] = {}
    reference_candidates: dict[str, dict[str, list[str]]] = {}
    discovery_by_origin = {
        origin_id: [discovered for discovered in config["discoveredSources"] if origin_id in discovered["discovery"]["fromSourceIds"]]
        for origin_id in {origin_id for source in config["discoveredSources"] for origin_id in source["discovery"]["fromSourceIds"]}
    }
    for source in config["sources"]:
        source_pipeline = pipeline["sources"][source["id"]]
        if source.get("fetchEnabled", True) is False:
            parsed_by_source[source["id"]] = []
            continue
        try:
            body, content_type = fetch_body(source, timeout)
            if not isinstance(body, str) or (content_type or "").split(";", 1)[0].strip().lower() not in source["expectedContentTypes"]:
                raise ContractError(f"personal feed source {source['id']} returned an unexpected response")
            source_pipeline["fetched"] = True
            source_pipeline["responseBytes"] = len(body.encode("utf-8"))
            parsed_by_source[source["id"]] = extract_items(
                source, body, source_pipeline, discovery_by_origin.get(source["id"]),
            )
        except (ContractError, OSError, ValueError, urllib.error.URLError):
            if source.get("failurePolicy") != "isolate" or reseed_source_id == source["id"]:
                raise
            source_pipeline["isolatedFailure"] = True
            parsed_by_source[source["id"]] = []

    # Freshness and relevance use only successfully parsed candidates.  This
    # phase remains before state construction and before every model request.
    for source in config["sources"]:
        source_pipeline = pipeline["sources"][source["id"]]
        prior = state["sources"].get(source["id"], {"items": {}})["items"]
        raw_by_source[source["id"]], rejected_by_source[source["id"]] = _filter_items(
            source,
            parsed_by_source[source["id"]],
            prior,
            generated_at,
            now,
            config["policies"]["freshness"],
            source_pipeline,
            discovery_by_origin.get(source["id"]),
            discovered_links_by_source.setdefault(source["id"], {}),
            apply_source_relevance=not jev_enabled,
            manual_exclusions=manual_exclusions,
        )

    scan_history = copy.deepcopy(state.get("articlePageScans", {}))
    if article_page_discovery:
        _discover_links_from_article_pages(
            config, parsed_by_source, discovery_by_origin, discovered_links_by_source,
            pipeline, manual_exclusions, fetch_body, timeout, reference_candidates, scan_history, generated_at,
        )

    engineering_evidence: dict[str, str] = {}
    engineering_info = copy.deepcopy(state.get("engineeringDiscovery"))
    engineering = next((source for source in config["discoveredSources"] if source["id"] == ENGINEERING_SOURCE_ID), None)
    scan_date = now.astimezone(timezone.utc).date()
    engineering_cutoff = scan_date - timedelta(days=NEWS_MAX_AGE_DAYS)
    excluded_engineering = {url for value in manual_exclusions if (url := _engineering_ref(value))}
    if engineering is not None:
        raw_by_source[ENGINEERING_SOURCE_ID] = []
        rejected_by_source[ENGINEERING_SOURCE_ID] = set()
    if engineering is not None and jev_classifier is not None and article_page_discovery:
        engineering_info, promoted, rejected, engineering_evidence = _refresh_engineering(
            engineering, engineering_info, state, discovered_links_by_source, reference_candidates,
            fetch_body, timeout, jev_classifier, scan_date, generated_at, manual_exclusions,
            excluded_engineering, pipeline["sources"][ENGINEERING_SOURCE_ID],
            reseed=reseed_source_id == ENGINEERING_SOURCE_ID,
        )
        raw_by_source[ENGINEERING_SOURCE_ID] = promoted
        rejected_by_source[ENGINEERING_SOURCE_ID] = rejected

    # A discovered official source is deliberately independent: an inaccessible
    # article rejects that article only, never a successfully collected direct source.
    for source in config["discoveredSources"]:
        source_pipeline = pipeline["sources"][source["id"]]
        if source["id"] == ENGINEERING_SOURCE_ID:
            continue
        candidate_origins: dict[str, list[str]] = {}
        candidates: list[str] = []
        per_item_deferred = 0
        for origin_id in source["discovery"]["fromSourceIds"]:
            for links, deferred in discovered_links_by_source.get(origin_id, {}).get(source["id"], {}).values():
                per_item_deferred += deferred
                for url in links:
                    is_new_candidate = url not in candidate_origins
                    origins = candidate_origins.setdefault(url, [])
                    if origin_id not in origins:
                        origins.append(origin_id)
                    if is_new_candidate:
                        candidates.append(url)
        source_pipeline["discoveredLinks"] = len(candidates) + per_item_deferred
        maximum = source["transport"]["maxItems"]
        source_pipeline["deferredLinks"] = per_item_deferred + max(0, len(candidates) - maximum)
        promoted: list[dict[str, Any]] = []
        for url in candidates[:maximum]:
            source_pipeline["attemptedLinks"] += 1
            request_source = {**source, "fetchUrl": url}
            try:
                body, content_type = fetch_body(request_source, timeout)
                source_pipeline["fetched"] = True
                source_pipeline["responseBytes"] += len(body.encode("utf-8")) if isinstance(body, str) else 0
                normalized_content_type = (content_type or "").split(";", 1)[0].strip().lower()
                if not isinstance(body, str) or normalized_content_type not in source["expectedContentTypes"]:
                    raise ContractError("discovered official article returned an unexpected response")
                source_pipeline["parsedItems"] += 1
                item_parser = {
                    "meta_business_news_html": _meta_business_news_item,
                    "meta_business_help_html": _meta_business_help_item,
                    "meta_developer_blog_html": _meta_developer_blog_item,
                }[source["parser"]]
                promoted.append(item_parser(source, url, body, candidate_origins[url]))
                source_pipeline["validItems"] += 1
            except (ContractError, OSError, ValueError, urllib.error.URLError):
                # Discovery is optional. Reject only this candidate without logging its URL,
                # response, or exception text, and keep the direct-source collection usable.
                source_pipeline["rejectedLinks"] += 1
        prior = state["sources"].get(source["id"], {"items": {}})["items"]
        raw_by_source[source["id"]], filtered_out = _filter_items(
            source,
            promoted,
            prior,
            generated_at,
            now,
            config["policies"]["freshness"],
            source_pipeline,
        )
        rejected_by_source.setdefault(source["id"], set()).update(filtered_out)

    # Build state only after every candidate has been parsed and screened.
    # sourceContext, release notes, markup, and any model response remain local
    # variables and are deliberately excluded from this structure.
    verified_news_urls = {
        raw["url"]
        for source in config["discoveredSources"]
        for raw in raw_by_source[source["id"]]
    }
    verified_news_urls.update(
        record["url"]
        for source in config["discoveredSources"]
        for record in state["sources"].get(source["id"], {"items": {}})["items"].values()
        if _is_fresh(record, record["firstObservedAt"], now, config["policies"]["freshness"])
    )
    next_state: dict[str, Any] = {"schemaVersion": STATE_V5_SCHEMA_VERSION, "updatedAt": generated_at, "sources": {}, "articlePageScans": scan_history}
    presentation_candidates: list[tuple[str, dict[str, Any], dict[str, Any], list[str]]] = []
    for source in _all_sources(config):
        prior = state["sources"].get(source["id"], {"items": {}})["items"]
        current: dict[str, Any] = {}
        carried_forward_keys: set[str] = set()
        if source["id"] != reseed_source_id:
            for key, record in prior.items():
                if source["id"] == ENGINEERING_SOURCE_ID:
                    engineering_url = _engineering_ref(record["url"])
                    if (engineering_url is None or engineering_url in excluded_engineering
                        or not engineering_cutoff <= article_date(engineering_url) <= scan_date):
                        continue
                if _is_fresh(record, record["firstObservedAt"], now, config["policies"]["freshness"]):
                    current[key] = {
                        "url": record["url"],
                        "title": record["title"],
                        "publishedDate": record["publishedDate"],
                        "updatedDate": record["updatedDate"],
                        "matchEvidence": record["matchEvidence"],
                        "publicationStatus": record["publicationStatus"],
                        "publicationEvidence": record["publicationEvidence"],
                        "fingerprint": record["fingerprint"],
                        "firstObservedAt": record["firstObservedAt"],
                        "lastObservedAt": record["lastObservedAt"],
                        "presentation": record["presentation"],
                        **({"officialReferences": record["officialReferences"]} if record.get("officialReferences") else {}),
                    }
                    carried_forward_keys.add(key)
        for key in rejected_by_source[source["id"]]:
            current.pop(key, None)
            carried_forward_keys.discard(key)
        for raw in raw_by_source[source["id"]]:
            existing = prior.get(raw["key"])
            cached = existing.get("presentation") if existing and existing.get("fingerprint") == raw["fingerprint"] else None
            if _canonical_url(raw["url"]) in manual_exclusions:
                # Preserve a previous decision for immediate reversal without
                # spending a Jev request on an article hidden by human review.
                publication_status, publication_evidence = (
                    (existing["publicationStatus"], existing["publicationEvidence"])
                    if existing is not None
                    else ("drop", ["manual-exclusion"])
                )
            elif source["id"] == ENGINEERING_SOURCE_ID:
                publication_status, publication_evidence = PUBLICATION_INCLUDED, [engineering_evidence[raw["key"]]]
            else:
                publication_status, publication_evidence = (
                    jev_classifier(source, raw)
                    if jev_classifier is not None
                    else _classify_publication(source, raw)
                )
            record = {
                "url": raw["url"],
                "title": raw["title"],
                "publishedDate": raw["publishedDate"],
                "updatedDate": raw["updatedDate"],
                "matchEvidence": raw["matchEvidence"],
                "publicationStatus": publication_status,
                "publicationEvidence": publication_evidence,
                "fingerprint": raw["fingerprint"],
                "firstObservedAt": existing["firstObservedAt"] if existing else generated_at,
                "lastObservedAt": generated_at,
                "presentation": cached or _missing_bilingual_presentation(raw["fingerprint"], DEFAULT_PRESENTATION_GENERATOR_REVISION),
            }
            if source["classification"] == "unofficial":
                discovered_references = reference_candidates.get(source["id"], {}).get(raw["key"])
                if discovered_references is not None:
                    references = [url for url in discovered_references if "/business/help/" in url or url in verified_news_urls]
                else:
                    references = existing.get("officialReferences", []) if existing else []
                references = [url for url in dict.fromkeys(references) if _canonical_url(url) not in manual_exclusions][:10]
                if references:
                    record["officialReferences"] = references
            current[raw["key"]] = record
            carried_forward_keys.discard(raw["key"])
            pending_locales = (
                _pending_presentation_locales(record["presentation"])
                if publication_status == PUBLICATION_INCLUDED and _canonical_url(record["url"]) not in manual_exclusions
                else []
            )
            due_locales = [
                locale
                for locale in pending_locales
                if _retry_is_due(retry_queue.get(_retry_queue_key(source["id"], raw["key"], locale)), now)
            ]
            if due_locales:
                presentation_candidates.append((source["id"], record, raw, due_locales))
                stats["eligible"] += 1
                stats["sources"][source["id"]]["eligible"] += 1
            elif pending_locales:
                stats["retryDeferred"] += 1
                stats["sources"][source["id"]]["retryDeferred"] += 1
                if any(
                    retry_queue.get(_retry_queue_key(source["id"], raw["key"], locale), {}).get("quarantined", False)
                    for locale in pending_locales
                ):
                    stats["retryQuarantined"] += 1
                    stats["sources"][source["id"]]["retryQuarantined"] += 1
        retained: dict[str, Any] = {}
        for key, record in current.items():
            observed = datetime.fromisoformat(record["lastObservedAt"].replace("Z", "+00:00"))
            # Engineering keeps verified fresh articles without refetching them
            # just to advance lastObservedAt. Their published date is the deadline.
            if (
                source["id"] == ENGINEERING_SOURCE_ID or observed >= history_cutoff
                or (source["classification"] == "official" and record["publicationStatus"] == PUBLICATION_INCLUDED
                    and official_archive_date(record, scan_date) is not None)
            ):
                retained[key] = record
        next_state["sources"][source["id"]] = {"relevanceRevision": source["relevanceRevision"], "items": retained}
        pipeline["sources"][source["id"]]["retainedItems"] = len(retained)
        pipeline["sources"][source["id"]]["carriedForwardItems"] = sum(key in carried_forward_keys for key in retained)

    if engineering_info is not None:
        entries = engineering_info["entries"]
        for source_id, records in engineering_info["citations"].items():
            retained = next_state["sources"][source_id]["items"]
            for key in list(records):
                if key not in retained or _canonical_url(retained[key]["url"]) in manual_exclusions:
                    del records[key]
            for key, record in retained.items():
                refs = [url for url in record.pop("officialReferences", []) if _engineering_ref(url) is None]
                refs.extend(
                    url for url in records.get(key, [])
                    if url not in excluded_engineering and entries.get(url, {}).get("state") == "candidate"
                )
                if refs:
                    record["officialReferences"] = list(dict.fromkeys(refs))[:10]
        next_state["engineeringDiscovery"] = engineering_info

    # Remove queue entries for expired, replaced, completed, or excluded
    # records before the next state is validated and persisted. DROP records
    # remain in state for a future rule revision, but never retain presentation
    # work while excluded from the public feed.
    for queue_key, entry in list(retry_queue.items()):
        source_id, item_key, locale = queue_key
        record = next_state["sources"].get(source_id, {"items": {}})["items"].get(item_key)
        if (
            record is None
            or record["fingerprint"] != entry["fingerprint"]
            or record["publicationStatus"] != PUBLICATION_INCLUDED
            or _canonical_url(record["url"]) in manual_exclusions
            or _locale_presentation_complete(record["presentation"], locale)
        ):
            del retry_queue[queue_key]

    presentation_candidates.sort(
        key=lambda pair: (
            pair[1]["updatedDate"] or pair[1]["publishedDate"] or pair[1]["firstObservedAt"],
            pair[1]["url"],
        ),
        reverse=True,
    )
    if present_item is not None or locale_item is not None:
        for source_id, record, raw, due_locales in presentation_candidates[:request_limit]:
            stats["attempted"] += 1
            stats["sources"][source_id]["attempted"] += 1
            pending = _pending_presentation_locales(record["presentation"])
            full_attempt = (
                present_item is not None
                and locale_item is None
                and len(pending) == len(SUPPORTED_LOCALES)
                and set(due_locales) == set(SUPPORTED_LOCALES)
            )
            if full_attempt:
                stats["localeAttempted"] += len(SUPPORTED_LOCALES)
                stats["sources"][source_id]["localeAttempted"] += len(SUPPORTED_LOCALES)
                try:
                    generated = present_item(record["title"], _presentation_context_for_model(raw, presentation_policy), presentation_policy)
                    record["presentation"] = _machine_bilingual_presentation(
                        record["fingerprint"], generated, generated_at, record["presentation"]["generatorRevision"]
                    )
                    _record_generation_path(stats, source_id, generated)
                    for locale in SUPPORTED_LOCALES:
                        retry_queue.pop(_retry_queue_key(source_id, raw["key"], locale), None)
                    stats["localeGenerated"] += len(SUPPORTED_LOCALES)
                    stats["sources"][source_id]["localeGenerated"] += len(SUPPORTED_LOCALES)
                except (KeyError, PresentationError, ValueError, OSError) as error:
                    failure_code = _presentation_failure_code(error)
                    _record_presentation_failure(stats, source_id, failure_code, error)
                    fallback_generated: dict[str, str] = {}
                    fallback_failures: dict[str, Exception] = {}
                    if fallback_item is not None:
                        stats["fallbackAttempts"] += 1
                        stats["sources"][source_id]["fallbackAttempts"] += 1
                        try:
                            fallback_generated, fallback_failures = fallback_item(
                                record["title"],
                                _presentation_context_for_model(raw, presentation_policy),
                                presentation_policy,
                            )
                        except (KeyError, PresentationError, ValueError, OSError) as fallback_error:
                            fallback_failures = {"unknown": fallback_error}
                        for locale, fallback_error in fallback_failures.items():
                            code = _presentation_failure_code(fallback_error)
                            _record_fallback_failure(stats, source_id, locale, code)

                    complete_locales = {
                        locale
                        for locale, (headline_key, summary_key) in {
                            "en": ("shortHeadlineEn", "summaryEn"),
                            "ja": ("shortHeadlineJa", "summaryJa"),
                        }.items()
                        if isinstance(fallback_generated.get(headline_key), str)
                        and isinstance(fallback_generated.get(summary_key), str)
                    }
                    if fallback_generated:
                        try:
                            record["presentation"] = _partial_bilingual_presentation(
                                record["fingerprint"], fallback_generated, generated_at,
                                record["presentation"]["generatorRevision"],
                            )
                        except (KeyError, PresentationError, ValueError) as fallback_error:
                            _record_fallback_failure(stats, source_id, "presentation", _presentation_failure_code(fallback_error))
                            complete_locales = set()
                            record["presentation"] = _missing_bilingual_presentation(record["fingerprint"], record["presentation"]["generatorRevision"])
                    else:
                        # Model errors must not block publication. The source title
                        # remains available while both generated locales stay missing.
                        record["presentation"] = _missing_bilingual_presentation(record["fingerprint"], record["presentation"]["generatorRevision"])

                    generated_locales = len(complete_locales)
                    fallback_failed_locales = len(set(SUPPORTED_LOCALES) - complete_locales)
                    if fallback_item is not None:
                        stats["fallbackGeneratedLocales"] += generated_locales
                        stats["fallbackFailedLocales"] += fallback_failed_locales
                        stats["localeGenerated"] += generated_locales
                        stats["localeFailed"] += fallback_failed_locales
                        stats["sources"][source_id]["fallbackGeneratedLocales"] += generated_locales
                        stats["sources"][source_id]["fallbackFailedLocales"] += fallback_failed_locales
                        stats["sources"][source_id]["localeGenerated"] += generated_locales
                        stats["sources"][source_id]["localeFailed"] += fallback_failed_locales
                    for locale in due_locales:
                        if locale in complete_locales:
                            retry_queue.pop(_retry_queue_key(source_id, raw["key"], locale), None)
                        else:
                            code = _presentation_failure_code(fallback_failures.get(locale, error))
                            _record_retry_failure(
                                retry_queue,
                                source_id,
                                raw["key"],
                                record["fingerprint"],
                                locale,
                                code,
                                generated_at,
                                provider_error_code=_provider_error_code(fallback_failures.get(locale, error)),
                            )
            elif locale_item is not None:
                # A previously successful locale is never regenerated merely
                # because its sibling is missing. Each locale has its own
                # lifecycle and can recover on a later run independently.
                locales_to_attempt = list(due_locales)
                # Existing Japanese text is historical output, not an implicit
                # retry target when a missing English field becomes available.
                for locale in locales_to_attempt:
                    if locale not in _pending_presentation_locales(record["presentation"]):
                        continue
                    stats["localeAttempted"] += 1
                    stats["sources"][source_id]["localeAttempted"] += 1
                    try:
                        generated = locale_item(
                            record["title"],
                            _presentation_context_for_model(raw, presentation_policy),
                            presentation_policy,
                            locale,
                        )
                        record["presentation"] = _merge_locale_presentation(
                            record["presentation"], record["fingerprint"], locale, generated, generated_at
                        )
                        _record_generation_path(stats, source_id, generated)
                        retry_queue.pop(_retry_queue_key(source_id, raw["key"], locale), None)
                        stats["localeGenerated"] += 1
                        stats["sources"][source_id]["localeGenerated"] += 1
                    except (KeyError, PresentationError, ValueError, OSError) as error:
                        code = _presentation_failure_code(error)
                        _record_presentation_failure(stats, source_id, code, error)
                        _record_retry_failure(
                            retry_queue,
                            source_id,
                            raw["key"],
                            record["fingerprint"],
                            locale,
                            code,
                            generated_at,
                            provider_error_code=_provider_error_code(error),
                        )
                        stats["localeFailed"] += 1
                        stats["sources"][source_id]["localeFailed"] += 1
            if any(_locale_presentation_complete(record["presentation"], locale) for locale in SUPPORTED_LOCALES):
                stats["generated"] += 1
                stats["sources"][source_id]["generated"] += 1
            else:
                stats["failed"] += 1
                stats["sources"][source_id]["failed"] += 1
    next_state["presentationRetryQueue"] = _retry_queue_payload(retry_queue)
    stats["deferred"] = max(0, stats["eligible"] - stats["attempted"])

    feed = build_feed(next_state, config, generated_at, manual_exclusions)
    validate_state(next_state, config)
    validate_feed(feed, config)
    assert_no_manual_exclusions(feed, manual_exclusions)
    _finalize_jev_routing_stats(jev_routing_stats, generated_at, run_status="succeeded")
    _write_presentation_stats(presentation_stats, stats)
    _write_source_pipeline_stats(source_pipeline_stats, pipeline)
    return feed, next_state


def collect_and_write(
    config_path: Path,
    state_path: Path,
    output_path: Path,
    timeout: float,
    *,
    manual_exclusions_path: Path = DEFAULT_MANUAL_EXCLUSIONS,
    now: datetime | None = None,
    fetch_body: Callable[[dict[str, Any], float], tuple[str, str]] = bounded_request,
    locale_item: Callable[[str, str, dict[str, Any], str], dict[str, str]] | None = None,
    presentation_limit: int | None = None,
    presentation_stats: dict[str, Any] | None = None,
    source_pipeline_stats: dict[str, Any] | None = None,
    reseed_source_id: str | None = None,
    retry_failed: bool = False,
    retry_json_validate_failed: bool = False,
    retry_legacy_http_400: bool = False,
    jev_classifier: Callable[[dict[str, Any], dict[str, Any]], tuple[str, list[str]]] | None = None,
    jev_routing_stats: dict[str, Any] | None = None,
    article_page_discovery: bool = True,
) -> dict[str, Any]:
    config = load_config(config_path)
    manual_exclusions = load_manual_exclusions(manual_exclusions_path, config)
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
    locale_renderer = locale_item if locale_item is not None else _locale_presentation_from_environment(timeout)
    feed, next_state = collect(
        config,
        state,
        timeout,
        now or datetime.now(timezone.utc),
        fetch_body,
        locale_item=locale_renderer,
        presentation_limit=presentation_limit,
        presentation_stats=presentation_stats,
        source_pipeline_stats=source_pipeline_stats,
        reseed_source_id=reseed_source_id,
        retry_failed=retry_failed,
        retry_json_validate_failed=retry_json_validate_failed,
        retry_legacy_http_400=retry_legacy_http_400,
        jev_classifier=jev_classifier,
        jev_routing_stats=jev_routing_stats,
        manual_exclusions=manual_exclusions,
        article_page_discovery=article_page_discovery,
    )
    # Both payloads are fully constructed and validated before either single-file atomic write.
    write_json(output_path, feed)
    write_json(state_path, next_state)
    return feed


def backfill_published_japanese(
    config: dict[str, Any],
    state: dict[str, Any],
    feed: dict[str, Any],
    manual_exclusions: frozenset[str],
    now: datetime,
    limit: int,
    translate: Callable[[str, str | None, dict[str, Any]], dict[str, str]],
    failure_diagnostics: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, int]]:
    """Fill missing Japanese fields for currently published items without fetching sources."""
    if state.get("schemaVersion") != STATE_V5_SCHEMA_VERSION or feed.get("schemaVersion") != FEED_V5_SCHEMA_VERSION:
        raise ContractError("published Japanese backfill requires current v5 state and feed")
    validate_state(state, config)
    validate_feed(feed, config)
    policy = config["policies"]["bilingualPresentation"]
    request_limit = _presentation_request_limit(limit, policy)
    if build_feed(state, config, feed["generatedAt"], manual_exclusions) != feed:
        raise ContractError("public feed and state differ; run the collector before backfill")

    next_state = copy.deepcopy(state)
    queue = _retry_queue_map(_migrate_presentation_retry_queue(next_state.get("presentationRetryQueue")))
    records: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for source_id, source_state in next_state["sources"].items():
        for key, record in source_state["items"].items():
            item_id = f"{source_id}-{record['fingerprint'][:20]}"
            if item_id in records:
                raise ContractError("published Japanese backfill found a duplicate item ID")
            records[item_id] = (source_id, key, record)

    stats = {"eligible": 0, "attempted": 0, "completed": 0, "headlineOnly": 0, "failed": 0}
    generated_at = _now(now)
    for item in feed["items"]:
        match = records.get(item["id"])
        if match is None or match[2]["url"] != item["url"]:
            raise ContractError("published Japanese backfill cannot resolve a public item")
        source_id, item_key, record = match
        presentation = record["presentation"]
        ja = presentation["locales"]["ja"]["fields"]
        en = presentation["locales"]["en"]["fields"]
        missing_headline = ja["shortHeadline"]["status"] == "missing"
        missing_summary = ja["summary"]["status"] == "missing"
        english_summary = en["summary"]["value"] if missing_summary else None
        if not (missing_headline or (missing_summary and english_summary)):
            continue
        stats["eligible"] += 1
        if not _retry_is_due(queue.get(_retry_queue_key(source_id, item_key, "ja")), now):
            continue
        if stats["attempted"] >= request_limit:
            continue
        stats["attempted"] += 1
        title = en["shortHeadline"]["value"] or record["title"]
        try:
            generated = translate(title, english_summary, policy)
            if english_summary:
                record["presentation"] = _merge_locale_presentation(
                    presentation, record["fingerprint"], "ja", generated, generated_at,
                    presentation["generatorRevision"],
                )
            else:
                headline = _text(generated["shortHeadlineJa"], "Japanese backfill headline")
                if len(headline) > policy["shortHeadlineMaxChars"]:
                    raise PresentationError("short_headline_invalid")
                updated = copy.deepcopy(presentation)
                fields = updated["locales"]["ja"]["fields"]
                fields["shortHeadline"] = _machine_presentation_field(
                    headline, fields["shortHeadline"]["inputHash"], generated_at
                )
                updated["locales"]["ja"] = _locale_from_fields(fields)
                record["presentation"] = updated
            queue.pop(_retry_queue_key(source_id, item_key, "ja"), None)
            if _locale_presentation_complete(record["presentation"], "ja"):
                stats["completed"] += 1
            else:
                stats["headlineOnly"] += 1
        except (KeyError, PresentationError, ValueError, OSError) as error:
            failure_code = _presentation_failure_code(error)
            _record_retry_failure(
                queue, source_id, item_key, record["fingerprint"], "ja",
                failure_code, generated_at,
                provider_error_code=_provider_error_code(error),
            )
            if failure_diagnostics is not None:
                attempts = error.attempts if isinstance(error, PresentationError) else 1
                if not isinstance(attempts, int) or isinstance(attempts, bool) or not 1 <= attempts <= 3:
                    attempts = 1
                headers = error.rate_limit_headers if isinstance(error, PresentationError) else {}
                if not isinstance(headers, dict):
                    headers = {}
                failure_diagnostics.append({
                    "sourceId": source_id,
                    "code": failure_code,
                    "attempts": attempts,
                    "providerErrorType": error.provider_error_type if isinstance(error, PresentationError) else None,
                    "providerErrorCode": _provider_error_code(error),
                    "retryAfter": headers.get("retry_after"),
                    "remainingTokens": headers.get("remaining_tokens"),
                    "resetTokens": headers.get("reset_tokens"),
                })
            stats["failed"] += 1
    if stats["attempted"]:
        next_state["updatedAt"] = generated_at
        next_state["presentationRetryQueue"] = _retry_queue_payload(queue)
    next_feed = build_feed(next_state, config, feed["generatedAt"], manual_exclusions)
    if [item["id"] for item in next_feed["items"]] != [item["id"] for item in feed["items"]]:
        raise ContractError("published Japanese backfill changed the public item list")
    validate_state(next_state, config)
    validate_feed(next_feed, config)
    return next_feed, next_state, stats


def backfill_published_japanese_and_write(
    config_path: Path,
    state_path: Path,
    output_path: Path,
    manual_exclusions_path: Path,
    timeout: float,
    limit: int,
    *,
    now: datetime | None = None,
    translate: Callable[[str, str | None, dict[str, Any]], dict[str, str]] | None = None,
) -> dict[str, int]:
    config = load_config(config_path)
    manual_exclusions = load_manual_exclusions(manual_exclusions_path, config)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    feed = json.loads(output_path.read_text(encoding="utf-8"))
    if translate is None:
        setting = os.environ.get("META_ADS_PERSONAL_FEED_JA_ENABLED", "").strip().lower() or "true"
        if setting != "true":
            raise ContractError("published Japanese backfill requires META_ADS_PERSONAL_FEED_JA_ENABLED=true or unset")
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise ContractError("published Japanese backfill requires OPENAI_API_KEY")
        next_request_at = 0.0

        def translate(title: str, english_summary: str | None, policy: dict[str, Any]) -> dict[str, str]:
            nonlocal next_request_at
            delay = max(0.0, next_request_at - time.monotonic())
            if delay:
                time.sleep(delay)
            try:
                return request_openai_japanese_backfill(
                    api_key=api_key, title=title, english_summary=english_summary,
                    short_headline_max_chars=policy["shortHeadlineMaxChars"],
                    summary_max_chars=policy["summaryMaxChars"], timeout=timeout,
                )
            finally:
                next_request_at = time.monotonic() + policy["minRequestIntervalSeconds"]

    failure_diagnostics: list[dict[str, Any]] = []
    next_feed, next_state, stats = backfill_published_japanese(
        config, state, feed, manual_exclusions, now or datetime.now(timezone.utc), limit, translate,
        failure_diagnostics=failure_diagnostics,
    )
    if next_feed != feed:
        write_json(output_path, next_feed)
    if next_state != state:
        write_json(state_path, next_state)
    for diagnostic in failure_diagnostics:
        print(
            "PUBLISHED_JA_BACKFILL_FAILURE: "
            f"source_id={diagnostic['sourceId']} code={diagnostic['code']} "
            f"attempts={diagnostic['attempts']} "
            f"error_type={diagnostic['providerErrorType'] or 'unavailable'} "
            f"error_code={diagnostic['providerErrorCode'] or 'unavailable'} "
            f"retry_after={diagnostic['retryAfter'] or 'unavailable'} "
            f"remaining_tokens={diagnostic['remainingTokens'] or 'unavailable'} "
            f"reset_tokens={diagnostic['resetTokens'] or 'unavailable'}"
        )
    return stats


def apply_manual_exclusions_to_public_feed(
    config_path: Path,
    state_path: Path,
    output_path: Path,
    manual_exclusions_path: Path = DEFAULT_MANUAL_EXCLUSIONS,
) -> dict[str, Any]:
    """Refresh the committed public feed from existing state without fetching."""
    config = load_config(config_path)
    manual_exclusions = load_manual_exclusions(manual_exclusions_path, config)
    state = validate_state(json.loads(state_path.read_text(encoding="utf-8")), config)
    if state["schemaVersion"] != STATE_V5_SCHEMA_VERSION:
        raise ContractError("manual exclusion refresh requires v5 state")
    current_feed = validate_feed(json.loads(output_path.read_text(encoding="utf-8")), config)
    if current_feed["schemaVersion"] != FEED_V5_SCHEMA_VERSION:
        raise ContractError("manual exclusion refresh requires v5 feed")
    feed = build_feed(state, config, current_feed["generatedAt"], manual_exclusions)
    validate_feed(feed, config)
    assert_no_manual_exclusions(feed, manual_exclusions)
    write_json(output_path, feed)
    return feed


def _parse_presentation_limit(value: str) -> int:
    if not re.fullmatch(r"[1-9][0-9]*", value):
        raise argparse.ArgumentTypeError("presentation limit must be a positive integer")
    return int(value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--manual-exclusions", type=Path, default=DEFAULT_MANUAL_EXCLUSIONS)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--apply-manual-exclusions-only",
        action="store_true",
        help="rebuild the public feed from saved state without fetching or model requests",
    )
    parser.add_argument(
        "--published-ja-backfill-only",
        action="store_true",
        help="translate missing Japanese fields in the current public feed without fetching sources",
    )
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--presentation-limit", type=_parse_presentation_limit, default=None)
    parser.add_argument("--jev-routing-report", type=Path, default=None)
    parser.add_argument("--disable-article-page-discovery", action="store_true", help="use RSS links only for this run")
    parser.add_argument("--reseed-source", default=None, help="re-evaluate one configured source under its current relevance revision")
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="clear the isolated presentation retry queue before this run",
    )
    parser.add_argument(
        "--retry-json-validate-failed",
        action="store_true",
        help="release only quarantined entries whose stored provider error code is json_validate_failed",
    )
    parser.add_argument(
        "--retry-legacy-http-400",
        action="store_true",
        help="with --retry-json-validate-failed, release reviewed legacy quarantined HTTP 400 entries",
    )
    args = parser.parse_args()
    if args.published_ja_backfill_only:
        if args.apply_manual_exclusions_only or args.reseed_source or args.retry_failed or args.retry_json_validate_failed or args.retry_legacy_http_400:
            print("FAIL: published Japanese backfill cannot be combined with collection or retry options", file=sys.stderr)
            return 1
        try:
            stats = backfill_published_japanese_and_write(
                args.config, args.state, args.output, args.manual_exclusions,
                args.timeout, args.presentation_limit or 1,
            )
        except (ContractError, OSError, ValueError, json.JSONDecodeError) as error:
            print(f"FAIL: {error}", file=sys.stderr)
            return 1
        print("PUBLISHED_JA_BACKFILL: " + " ".join(f"{key}={value}" for key, value in stats.items()))
        return 0
    if args.apply_manual_exclusions_only:
        try:
            feed = apply_manual_exclusions_to_public_feed(
                args.config, args.state, args.output, args.manual_exclusions
            )
        except (ContractError, OSError, ValueError, json.JSONDecodeError) as error:
            print(f"FAIL: {error}", file=sys.stderr)
            return 1
        print(f"PASS: refreshed public feed with {len(feed['items'])} item(s)")
        return 0
    run_failed = True
    failure_code: str | None = None
    try:
        stats: dict[str, Any] = {}
        pipeline: dict[str, Any] = {}
        jev_stats: dict[str, Any] = {}
        jev_classifier = _jev_publication_from_environment(args.timeout, jev_stats)
        feed = collect_and_write(
            args.config,
            args.state,
            args.output,
            args.timeout,
            manual_exclusions_path=args.manual_exclusions,
            presentation_limit=args.presentation_limit,
            presentation_stats=stats,
            source_pipeline_stats=pipeline,
            reseed_source_id=args.reseed_source,
            retry_failed=args.retry_failed,
            retry_json_validate_failed=args.retry_json_validate_failed,
            retry_legacy_http_400=args.retry_legacy_http_400,
            jev_classifier=jev_classifier,
            jev_routing_stats=jev_stats,
            article_page_discovery=not args.disable_article_page_discovery,
        )
        run_failed = False
    except SourceFetchError as error:
        failure_code = "source_fetch_failure"
        print(
            f"SOURCE_FETCH_FAILURE: id={error.source_id} code={error.reason} attempts={error.attempts}",
            file=sys.stderr,
        )
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    except (ContractError, OSError, ValueError, urllib.error.URLError) as error:
        failure_code = jev_stats.get("failureCode") or "collector_failure"
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    finally:
        if args.jev_routing_report is not None:
            if not jev_stats:
                setting = os.environ.get("META_ADS_JEV_ROUTING_ENABLED", "").strip().lower()
                jev_stats = {
                    "schemaVersion": "meta-ads-jev-routing/v1",
                    "runStatus": "started",
                    "enabled": setting == "true",
                    "routingEffect": setting == "true",
                    "requestedModelId": JEV_REQUESTED_MODEL_ID,
                    "questionSetVersion": JEV_QUESTION_SET_VERSION,
                    "rawProviderResponseStored": False,
                    "credentialStored": False,
                    "results": [],
                }
            _finalize_jev_routing_stats(
                jev_stats,
                _now(datetime.now(timezone.utc)),
                run_status="failed" if run_failed else "succeeded",
                failure_code=failure_code,
            )
            write_json(args.jev_routing_report, jev_stats)
    print(f"PASS: published {len(feed['items'])} personal feed item(s) from {len(feed['sources'])} source(s)")
    _print_presentation_stats(stats)
    _print_source_pipeline_stats(pipeline)
    if jev_stats:
        print(
            "JEV_ROUTING: "
            f"enabled={str(jev_stats['enabled']).lower()} "
            f"classified={jev_stats['summary']['classified']} "
            f"errors={jev_stats['summary']['errors']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
