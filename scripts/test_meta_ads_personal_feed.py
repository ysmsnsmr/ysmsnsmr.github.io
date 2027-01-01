from __future__ import annotations

import copy
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import call, patch
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.error import URLError

from meta_ads_tracker_contract import ContractError
from meta_ads_tracker_collect import SourceFetchError
import meta_ads_personal_feed as personal_feed
from meta_ads_personal_feed import (
    DEFAULT_CONFIG,
    FEED_SCHEMA_VERSION,
    FEED_V3_SCHEMA_VERSION,
    FEED_V4_SCHEMA_VERSION,
    FEED_V5_SCHEMA_VERSION,
    PRESENTATION_SCHEMA_VERSION,
    STATE_SCHEMA_VERSION,
    STATE_V3_SCHEMA_VERSION,
    STATE_V4_SCHEMA_VERSION,
    STATE_V5_SCHEMA_VERSION,
    JEV_PUBLICATION_STATUS,
    _classify_publication,
    _canonical_official_news_url,
    _jev_publication_from_environment,
    _meta_business_news_date,
    _locale_presentation_from_environment,
    _presentation_from_environment,
    _print_presentation_stats,
    _print_source_pipeline_stats,
    _rss_presentation_text,
    _shorten_rss_presentation_context,
    _missing_bilingual_presentation,
    _locale_from_fields,
    _merge_locale_presentation,
    _presentation_stats,
    _record_generation_path,
    PresentationOutput,
    backfill_published_japanese,
    build_feed,
    collect,
    collect_and_write,
    main,
    extract_items,
    load_config,
    migrate_feed_v2_to_v3,
    migrate_state_v2_to_v3,
    migrate_state_v3_to_v4,
    migrate_state_v4_to_v5,
    validate_config,
    validate_feed,
    validate_state,
)
from meta_ads_personal_feed_presentation import PresentationError
from validate_meta_ads_personal_feed import validate_current_relevance_revisions


NOW = datetime(2026, 8, 29, 9, 0, tzinfo=timezone.utc)
V3_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "meta_ads_personal_feed_v3.json"
V4_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "meta_ads_personal_feed_v4.json"
SOCIAL_MEDIA_TODAY = """<rss><channel>
<item><title>Meta expands Ads Manager campaign controls</title><link>https://www.socialmediatoday.com/news/meta-expands-ads-manager-campaign-controls/123456/</link><description>Meta announced new campaign controls for advertisers.</description><pubDate>Fri, 29 Aug 2026 02:00:00 -0400</pubDate></item>
<item><title>Meta launches a new AI subscription</title><link>https://www.socialmediatoday.com/news/meta-ai-subscription/123457/</link><description>Meta announced a consumer subscription package.</description><pubDate>Fri, 29 Aug 2026 01:00:00 -0400</pubDate></item>
</channel></rss>"""
SOCIAL_MEDIA_TODAY_TOPIC = """<rss><channel>
<item><title>Meta removes option to exclude ad placements</title><link>https://www.socialmediatoday.com/news/meta-removes-option-to-exclude-ad-placements/828461/</link><description>Meta advertisers may lose the option to exclude ad placements from campaign ad sets.</description><pubDate>Thu, 20 Aug 2026 17:53:57 -0400</pubDate></item>
<item><title>Meta publishes holiday marketing guides</title><link>https://www.socialmediatoday.com/news/meta-publishes-holiday-marketing-guides/827856/</link><description>Meta recommends Advantage+ campaign planning and ads learning before the holiday season.</description><pubDate>Thu, 13 Aug 2026 15:33:30 -0400</pubDate></item>
<item><title>Meta expands access to Creator Studio app</title><link>https://www.socialmediatoday.com/news/meta-expands-access-to-creator-studio-app/827745/</link><description>The app helps creators manage content and audience insights on Facebook.</description><pubDate>Wed, 12 Aug 2026 15:23:02 -0400</pubDate></item>
</channel></rss>"""
JON = """<rss><channel>
<item><title>How to review a new Meta Ads setting</title><link>https://www.jonloomer.com/meta-ads-manager-rollout/</link><description>Review the new setting before changing a campaign.</description><category>Meta Advertising</category><pubDate>Fri, 29 Aug 2026 02:00:00 +0000</pubDate></item>
<item><title>General marketing notes</title><link>https://www.jonloomer.com/general-marketing-notes/</link><category>Marketing</category></item>
</channel></rss>"""
JON_WITH_OFFICIAL_LINK = """<rss><channel>
<item>
  <title>One-Click CAPI Activated, New Meta Ads Features, and More</title>
  <link>https://www.jonloomer.com/one-click-capi-activated/</link>
  <description><![CDATA[
    <p>Meta published an <a href="https://www.facebook.com/business/news/pixel-conversionsapi-updates?utm_source=jon#announcement">official announcement</a>.</p>
    <p><a href="https://www.facebook.com/business/news/pixel-conversionsapi-updates">Duplicate canonical URL</a></p>
    <p><a href="https://www.facebook.com.evil.example/business/news/not-official">Lookalike host</a></p>
    <p><a href="http://www.facebook.com/business/news/not-https">Insecure URL</a></p>
    <p><a href="https://www.facebook.com/business/help/not-news">Wrong path</a></p>
  ]]></description>
  <category>Meta Advertising</category>
  <pubDate>Thu, 14 May 2026 11:30:51 +0000</pubDate>
</item>
</channel></rss>"""
SOCIAL_MEDIA_TODAY_WITH_OFFICIAL_LINK = """<rss><channel>
<item>
  <title>Meta adds more creator partnership tools for advertisers</title>
  <link>https://www.socialmediatoday.com/news/meta-adds-more-creator-partnership-tools/830480/</link>
  <description><![CDATA[
    <p>Meta has added new campaign tools for advertiser partnerships.</p>
    <p><a href="https://www.facebook.com/business/news/pixel-conversionsapi-updates?utm_source=social">Official announcement</a></p>
  ]]></description>
  <pubDate>Tue, 15 Sep 2026 12:00:00 -0400</pubDate>
</item>
</channel></rss>"""
META_BUSINESS_NEWS = """<!doctype html><html><head>
<meta property="og:url" content="https://www.facebook.com/business/news/pixel-conversionsapi-updates">
<meta property="og:type" content="article">
<meta property="og:title" content="Removing Technical Barriers to Help Businesses Get More From Their Ads">
<meta property="og:description" content="Meta announces updates to the Meta Pixel and Conversions API for advertisers.">
</head><body><main><span>Announcement</span><span>April 15, 2026</span></main>
<script>Announcement January 1, 1999</script></body></html>"""
META = """<rss><channel><item><title>Meta Ads product update</title><link>https://about.fb.com/news/2026/08/product-update/</link><description>Meta announced a product update for advertisers.</description><pubDate>Fri, 29 Aug 2026 02:00:00 +0000</pubDate></item></channel></rss>"""
ADS_UPLOADER_OLD = """<html><body><article><a href="/blog/meta-ads-guide"><h2>Meta Ads guide</h2></a><p>Practical ad campaign guidance.</p><time dateTime="2025-01-01">January 1</time></article></body></html>"""
ADS_UPLOADER_RECENT = """<html><body><article><div><a href="/blog/category/meta-ads/campaign-management">Campaign Management</a></div><a href="/blog/meta-ads-updates"><h2>Meta Ads Updates</h2></a><p>Recent changes to Meta Ads campaigns.</p><time dateTime="2026-09-29">September 29</time></article><article><a href="/blog/facebook-ads-playbook"><h2>Facebook Ads Playbook</h2></a><p>How to plan creative and targeting.</p><time dateTime="2026-09-27">September 27</time></article><script>ignore this article markup</script></body></html>"""
SDK = json.dumps([{
    "tag_name": "v27.0.0", "name": "v27.0.0", "html_url": "https://github.com/facebook/facebook-nodejs-business-sdk/releases/tag/v27.0.0", "body": "Adds the latest Marketing API release support.", "published_at": "2026-08-29T01:00:00Z", "updated_at": "2026-08-29T02:00:00Z", "draft": False, "prerelease": False,
}])


class PersonalFeedTest(unittest.TestCase):
    def test_presentation_v3_preserves_a_completed_field_when_its_sibling_is_retried(self) -> None:
        fingerprint = "a" * 64
        initial = _missing_bilingual_presentation(fingerprint, "bilingual-v1")
        initial["locales"]["en"]["fields"]["shortHeadline"] = {
            "status": "machine", "value": "Existing headline", "inputHash": initial["locales"]["en"]["fields"]["shortHeadline"]["inputHash"], "generatedAt": "2026-09-01T00:00:00Z", "reviewedAt": None,
        }
        initial["locales"]["en"] = _locale_from_fields(initial["locales"]["en"]["fields"])
        # Rebuild the derived envelope through a normal merge. The existing
        # headline must not be overwritten when only the summary was missing.
        merged = _merge_locale_presentation(
            initial,
            fingerprint,
            "en",
            {"shortHeadlineEn": "Replacement headline", "summaryEn": "New summary"},
            "2026-09-02T00:00:00Z",
        )
        fields = merged["locales"]["en"]["fields"]
        self.assertEqual(fields["shortHeadline"]["value"], "Existing headline")
        self.assertEqual(fields["summary"]["value"], "New summary")
        self.assertEqual(merged["locales"]["en"]["status"], "machine")

    def test_presentation_path_log_contains_only_safe_path_counts(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        stats = _presentation_stats(self.config, True, 1, policy)
        _record_generation_path(stats, "meta-product-news-rss", PresentationOutput({"shortHeadlineEn": "Headline", "summaryEn": "Summary"}, "plaintext_fallback"))
        output = io.StringIO()
        with redirect_stdout(output):
            _print_presentation_stats(stats)
        self.assertIn("PRESENTATION_PATH: path=plaintext_fallback count=1", output.getvalue())
        self.assertIn("PRESENTATION_SOURCE_PATH: id=meta-product-news-rss path=plaintext_fallback count=1", output.getvalue())

    def setUp(self) -> None:
        self.config = load_config()
        # Existing parser/collector fixtures exercise all supported sources.
        sdk = next(source for source in self.config["sources"] if source["id"] == "meta-business-sdk-releases")
        sdk.update(fetchEnabled=True, publishEnabled=True)

    def test_sdk_fetch_disabled_preserves_existing_entries_and_blocks_reseed(self) -> None:
        enabled = copy.deepcopy(self.config)
        feed, state = collect(enabled, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}, 1, NOW, self.fetcher())
        sdk_id = "meta-business-sdk-releases"
        self.assertTrue(state["sources"][sdk_id]["items"])
        disabled = load_config()
        self.assertIs(next(source for source in disabled["sources"] if source["id"] == sdk_id)["fetchEnabled"], False)
        fetch = self.fetcher()
        calls = []

        def guarded_fetch(source, timeout):
            calls.append(source["id"])
            if source["id"] == sdk_id:
                self.fail("disabled SDK source was fetched")
            return fetch(source, timeout)

        stats = {}
        updated_feed, updated_state = collect(disabled, state, 1, NOW, guarded_fetch, source_pipeline_stats=stats)
        self.assertNotIn(sdk_id, calls)
        self.assertEqual(updated_state["sources"][sdk_id], state["sources"][sdk_id])
        self.assertTrue(any(item["sourceId"] == sdk_id for item in feed["items"]))
        self.assertFalse(any(item["sourceId"] == sdk_id for item in updated_feed["items"]))
        self.assertFalse(stats["sources"][sdk_id]["fetchEnabled"])
        with self.assertRaisesRegex(ContractError, "cannot reseed"):
            collect(disabled, state, 1, NOW, guarded_fetch, reseed_source_id=sdk_id)
        invalid = copy.deepcopy(disabled)
        next(source for source in invalid["sources"] if source["id"] == sdk_id)["fetchEnabled"] = "false"
        with self.assertRaisesRegex(ContractError, "fetchEnabled must be a boolean"):
            validate_config(invalid)
        invalid = copy.deepcopy(disabled)
        next(source for source in invalid["sources"] if source["id"] == sdk_id)["publishEnabled"] = "false"
        with self.assertRaisesRegex(ContractError, "publishEnabled must be a boolean"):
            validate_config(invalid)

    def fetcher(self, *, fail: bool = False, bodies: dict[str, str] | None = None):
        source_bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON,
            "adsuploader-blog": ADS_UPLOADER_OLD,
        }
        if bodies:
            source_bodies.update(bodies)

        def fetch(source: dict, _timeout: float) -> tuple[str, str]:
            if fail:
                raise URLError("response body must not be retained")
            if source["parser"] == "article_page_html":
                return "<html><article></article></html>", "text/html; charset=utf-8"
            if source["parser"] == "github_releases":
                content_type = "application/json; charset=utf-8"
            elif source["parser"] in {"meta_business_news_html", "meta_business_help_html", "meta_developer_blog_html", "adsuploader_blog_html"}:
                content_type = "text/html; charset=utf-8"
            else:
                content_type = "application/rss+xml; charset=UTF-8"
            body = source_bodies.get(source["id"], META_BUSINESS_NEWS)
            return body, content_type

        return fetch

    def test_config_adds_keyword_filtered_and_discovered_official_sources(self) -> None:
        sources = {source["id"]: source for source in self.config["sources"]}
        discovered = {source["id"]: source for source in self.config["discoveredSources"]}
        self.assertEqual(set(sources), {"meta-product-news-rss", "meta-business-sdk-releases", "social-media-today-meta-ads", "jon-loomer-meta-ads", "adsuploader-blog"})
        self.assertEqual(set(discovered), {"meta-business-news-discovered", "meta-developer-blog-discovered", "meta-business-help-discovered", "meta-engineering-discovered"})
        self.assertEqual(sources["social-media-today-meta-ads"]["sourceUrl"], "https://www.socialmediatoday.com/topic/facebook/")
        self.assertEqual(sources["social-media-today-meta-ads"]["fetchUrl"], "https://www.socialmediatoday.com/feeds/topic/facebook/")
        self.assertEqual(sources["social-media-today-meta-ads"]["match"]["kind"], "all_groups")
        self.assertEqual(sources["social-media-today-meta-ads"]["match"]["groupSearchFields"], ["title", "title_and_context"])
        self.assertEqual(sources["social-media-today-meta-ads"]["relevanceRevision"], "social-media-today-meta-ads-v2")
        self.assertEqual(sources["jon-loomer-meta-ads"]["fetchUrl"], "https://www.jonloomer.com/feed/")
        self.assertEqual(sources["jon-loomer-meta-ads"]["match"]["kind"], "rss_category_and_terms")
        self.assertEqual(sources["jon-loomer-meta-ads"]["relevanceRevision"], "jon-loomer-v3")
        self.assertEqual(sources["adsuploader-blog"]["fetchUrl"], "https://adsuploader.com/blog")
        self.assertEqual(sources["adsuploader-blog"]["classification"], "unofficial")
        self.assertEqual(sources["adsuploader-blog"]["transport"]["maxItems"], 12)
        self.assertEqual(sources["adsuploader-blog"]["failurePolicy"], "isolate")
        self.assertEqual(sources["meta-business-sdk-releases"]["parser"], "github_releases")
        self.assertEqual(discovered["meta-business-news-discovered"]["classification"], "official")
        self.assertEqual(
            discovered["meta-business-news-discovered"]["discovery"]["fromSourceIds"],
            ["jon-loomer-meta-ads", "social-media-today-meta-ads"],
        )
        self.assertEqual(discovered["meta-business-news-discovered"]["relevanceRevision"], "meta-business-news-discovered-v2")
        self.assertEqual(discovered["meta-business-news-discovered"]["transport"]["allowedFetchHosts"], ["www.facebook.com"])
        self.assertEqual(discovered["meta-developer-blog-discovered"]["transport"]["allowedFetchHosts"], ["developers.facebook.com"])
        self.assertFalse(self.config["policies"]["persistRawResponseBody"])
        self.assertEqual(sources["meta-product-news-rss"]["match"]["kind"], "all")
        self.assertEqual(sources["meta-product-news-rss"]["relevanceRevision"], "meta-ads-lanes-v1")
        self.assertEqual(self.config["policies"]["freshness"]["maxItemAgeDays"], 365)
        self.assertEqual(self.config["policies"]["bilingualPresentation"]["maxRequestsPerRun"], 50)
        self.assertEqual(self.config["policies"]["bilingualPresentation"]["minRequestIntervalSeconds"], 12)
        self.assertEqual(self.config["policies"]["bilingualPresentation"]["maxAttempts"], 3)
        self.assertEqual(self.config["policies"]["bilingualPresentation"]["maxRetryDelaySeconds"], 60)
        self.assertTrue(all(source["contentLanguage"] == "en" for source in [*sources.values(), *discovered.values()]))
        self.assertTrue(all(source["platformIds"] for source in [*sources.values(), *discovered.values()]))

    def test_adsuploader_blog_index_extracts_recent_cards_with_a_bounded_count(self) -> None:
        source = next(item for item in self.config["sources"] if item["id"] == "adsuploader-blog")
        source["transport"]["maxItems"] = 1
        items = extract_items(source, ADS_UPLOADER_RECENT)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Meta Ads Updates")
        self.assertEqual(items[0]["url"], "https://adsuploader.com/blog/meta-ads-updates")
        self.assertEqual(items[0]["publishedDate"], "2026-09-29")
        self.assertEqual(items[0]["sourceContext"], "Recent changes to Meta Ads campaigns.")
        with self.assertRaisesRegex(ContractError, "incomplete article index"):
            extract_items(source, "<html><body>No article cards</body></html>")
        with self.assertRaisesRegex(ContractError, "invalid article card"):
            extract_items(source, ADS_UPLOADER_RECENT.replace('dateTime="2026-09-29"', ""))

    def test_adsuploader_failure_isolated_without_losing_previous_articles(self) -> None:
        now = datetime(2026, 9, 29, 9, 0, tzinfo=timezone.utc)
        empty_state = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        first_feed, first_state = collect(
            self.config, empty_state, 1, now,
            self.fetcher(bodies={"adsuploader-blog": ADS_UPLOADER_RECENT}),
            jev_classifier=lambda _source, _raw: ("included", ["test:relevant"]),
        )
        self.assertEqual(len(first_state["sources"]["adsuploader-blog"]["items"]), 2)
        self.assertEqual(sum(item["sourceId"] == "adsuploader-blog" for item in first_feed["items"]), 2)

        def blocked_fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["id"] == "adsuploader-blog":
                raise SourceFetchError(source["id"], "http_status=403", 2)
            return self.fetcher()(source, timeout)

        pipeline: dict = {}
        second_feed, second_state = collect(
            self.config, first_state, 1, now + timedelta(days=1), blocked_fetch,
            source_pipeline_stats=pipeline,
            jev_classifier=lambda _source, _raw: ("included", ["test:relevant"]),
        )
        self.assertTrue(pipeline["sources"]["adsuploader-blog"]["isolatedFailure"])
        self.assertEqual(first_state["sources"]["adsuploader-blog"]["items"], second_state["sources"]["adsuploader-blog"]["items"])
        self.assertEqual(sum(item["sourceId"] == "adsuploader-blog" for item in second_feed["items"]), 2)

        def malformed_fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["id"] == "adsuploader-blog":
                return "<html><body>No cards</body></html>", "text/html"
            return self.fetcher()(source, timeout)

        malformed_pipeline: dict = {}
        _malformed_feed, malformed_state = collect(
            self.config, first_state, 1, now + timedelta(days=1), malformed_fetch,
            source_pipeline_stats=malformed_pipeline,
            jev_classifier=lambda _source, _raw: ("included", ["test:relevant"]),
        )
        self.assertTrue(malformed_pipeline["sources"]["adsuploader-blog"]["isolatedFailure"])
        self.assertEqual(first_state["sources"]["adsuploader-blog"]["items"], malformed_state["sources"]["adsuploader-blog"]["items"])
        with self.assertRaises(SourceFetchError):
            collect(self.config, first_state, 1, now + timedelta(days=1), blocked_fetch, reseed_source_id="adsuploader-blog")

    def test_manual_exclusions_are_validated_and_match_the_reviewed_urls(self) -> None:
        manifest = json.loads(personal_feed.DEFAULT_MANUAL_EXCLUSIONS.read_text(encoding="utf-8"))
        urls = personal_feed.validate_manual_exclusions(manifest, self.config)
        self.assertEqual(len(urls), 41)
        self.assertIn("https://engineering.fb.com/2026/04/02/developer-tools/kernelevolve-how-metas-ranking-engineer-agent-optimizes-ai-infrastructure/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-says-it-has-banned-more-than-15m-teen-accounts-in-australia/876633/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-faces-more-fines-and-lawsuits-over-ads-and-ai/886125/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-implements-teen-restrictions-in-the-us/886121/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/algorithmic-feeds-fuel-regret-among-us-social-media-users/877173/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/more-than-40-of-linkedin-posts-flagged-as-ai-generated/876372/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-hires-bipartisan-political-team/873403/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-hit-with-25b-fine-over-privacy-breaches/833798/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-tiktok-and-google-push-back-on-california-law/873955/", urls)
        self.assertIn("https://www.jonloomer.com/chatgpt-ads-initial-impressions/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-settles-landmark-lawsuit-for-18b/828900/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/will-meta-be-found-guilty-of-driving-social-media-addiction/828553/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/how-social-platforms-measure-video-views/828349/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/social-media-platforms-resist-uk-safety-disclosures/832199/", urls)
        self.assertIn("https://www.jonloomer.com/qvt/15-discontinued-facebook-ads-features/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-highlights-rising-brand-opportunities-in-womens-sports/828348/", urls)
        self.assertIn("https://www.jonloomer.com/push-delivery-tests-chatgpt-ads-updates/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-outlines-political-ad-restrictions/832444/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/ai-favors-brands-with-an-active-social-media-presence/832450/", urls)
        self.assertIn("https://www.jonloomer.com/chatgpt-ads-automated-bidding-placements-url-parameters/", urls)
        self.assertIn("https://www.socialmediatoday.com/news/meta-assists-with-scam-crackdown-in-west-africa/832925/", urls)
        self.assertIn("https://www.jonloomer.com/qvt/restriction-period-political-ads/", urls)

        duplicate = copy.deepcopy(manifest)
        duplicate["entries"].append(duplicate["entries"][0])
        with self.assertRaisesRegex(ContractError, "duplicates"):
            personal_feed.validate_manual_exclusions(duplicate, self.config)

        unsafe = copy.deepcopy(manifest)
        unsafe["entries"][0]["url"] = "https://www.jonloomer.com.evil.example/story/"
        with self.assertRaisesRegex(ContractError, "canonical configured content URL"):
            personal_feed.validate_manual_exclusions(unsafe, self.config)

    def test_manual_exclusion_survives_jev_reclassification_and_can_be_reversed(self) -> None:
        excluded_url = "https://www.jonloomer.com/meta-ads-manager-rollout/"
        generated_titles: list[str] = []

        def locale_presenter(title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            generated_titles.append(title)
            if locale == "en":
                return {"shortHeadlineEn": "English headline", "summaryEn": "English summary"}
            return {"shortHeadlineJa": "日本語の見出し", "summaryJa": "日本語の要約"}

        initial = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        baseline, seeded = collect(
            self.config, initial, 1, NOW, self.fetcher(),
            jev_classifier=lambda _source, _raw: ("included", ["jev:unclear"]),
        )
        self.assertIn(excluded_url, {item["url"] for item in baseline["items"]})
        jev_titles: list[str] = []

        def reclassify(_source: dict[str, Any], raw: dict[str, Any]) -> tuple[str, list[str]]:
            jev_titles.append(raw["title"])
            return "included", ["jev:strategic_signal"]

        feed, state = collect(
            self.config, seeded, 1, NOW.replace(day=30), self.fetcher(),
            locale_item=locale_presenter,
            jev_classifier=reclassify,
            manual_exclusions=frozenset({excluded_url}),
        )
        self.assertNotIn(excluded_url, {item["url"] for item in feed["items"]})
        self.assertEqual(
            state["sources"]["jon-loomer-meta-ads"]["items"][excluded_url]["publicationStatus"],
            "included",
        )
        self.assertNotIn("How to review a new Meta Ads setting", generated_titles)
        self.assertNotIn("How to review a new Meta Ads setting", jev_titles)

        feed, _ = collect(
            self.config, state, 1, NOW.replace(day=31), self.fetcher(),
            jev_classifier=reclassify,
            manual_exclusions=frozenset({excluded_url}),
        )
        self.assertNotIn(excluded_url, {item["url"] for item in feed["items"]})
        restored, _ = collect(
            self.config, state, 1, NOW.replace(day=31), self.fetcher(),
            jev_classifier=reclassify,
        )
        self.assertIn(excluded_url, {item["url"] for item in restored["items"]})

    def test_manual_exclusion_refresh_changes_public_feed_without_state_or_fetch(self) -> None:
        excluded_url = "https://www.jonloomer.com/meta-ads-manager-rollout/"
        initial = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        feed, state = collect(self.config, initial, 1, NOW, self.fetcher())
        self.assertIn(excluded_url, {item["url"] for item in feed["items"]})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "state.json"
            feed_path = root / "feed.json"
            exclusions_path = root / "exclusions.json"
            personal_feed.write_json(state_path, state)
            personal_feed.write_json(feed_path, feed)
            personal_feed.write_json(exclusions_path, {
                "schemaVersion": personal_feed.MANUAL_EXCLUSIONS_SCHEMA_VERSION,
                "entries": [{"url": excluded_url, "reason": "human-reviewed-out-of-scope"}],
            })
            state_bytes = state_path.read_bytes()
            updated = personal_feed.apply_manual_exclusions_to_public_feed(
                DEFAULT_CONFIG, state_path, feed_path, exclusions_path
            )
            self.assertNotIn(excluded_url, {item["url"] for item in updated["items"]})
            self.assertEqual(state_path.read_bytes(), state_bytes)
            self.assertEqual(updated["generatedAt"], feed["generatedAt"])
            with self.assertRaisesRegex(ContractError, "manually excluded"):
                personal_feed.assert_no_manual_exclusions(feed, frozenset({excluded_url}))

            personal_feed.write_json(exclusions_path, {
                "schemaVersion": personal_feed.MANUAL_EXCLUSIONS_SCHEMA_VERSION,
                "entries": [],
            })
            restored = personal_feed.apply_manual_exclusions_to_public_feed(
                DEFAULT_CONFIG, state_path, feed_path, exclusions_path
            )
            self.assertIn(excluded_url, {item["url"] for item in restored["items"]})

    def test_current_relevance_revision_gate_requires_reseeded_state(self) -> None:
        state = {
            "schemaVersion": STATE_V4_SCHEMA_VERSION,
            "updatedAt": None,
            "sources": {
                source["id"]: {"relevanceRevision": source["relevanceRevision"], "items": {}}
                for source in [*self.config["sources"], *self.config["discoveredSources"]]
            },
        }
        validate_state(state, self.config)
        validate_current_relevance_revisions(state, self.config)

        stale = copy.deepcopy(state)
        stale["sources"]["meta-product-news-rss"]["relevanceRevision"] = "legacy-v2"
        with self.assertRaisesRegex(ContractError, "source-local reseed.*meta-product-news-rss"):
            validate_current_relevance_revisions(stale, self.config)

        stale = copy.deepcopy(state)
        stale["sources"]["meta-business-news-discovered"]["relevanceRevision"] = "legacy-v2"
        with self.assertRaisesRegex(ContractError, "source-local reseed.*meta-business-news-discovered"):
            validate_current_relevance_revisions(stale, self.config)

    def test_included_drop_publication_matches_the_reviewed_fifteen_item_set(self) -> None:
        sources = {source["id"]: source for source in [*self.config["sources"], *self.config["discoveredSources"]]}
        cases = [
            ("jon-loomer-meta-ads", "How to Approach Meta Advertising Control", "", "included"),
            ("jon-loomer-meta-ads", "Meta Introduces a New Automatic Events Feature", "", "included"),
            ("jon-loomer-meta-ads", "Reply to Keywords Meta Ads Feature", "", "included"),
            ("jon-loomer-meta-ads", "Meta Is Removing Placement Controls From Ad Sets", "", "included"),
            ("jon-loomer-meta-ads", "ChatGPT Ads Get Automated Bidding, Placements, and URL Parameters", "Meta advertisers did not see this feature until last year.", "drop"),
            ("social-media-today-meta-ads", "Meta removes option to exclude ad placements", "", "included"),
            ("social-media-today-meta-ads", "Meta adds AI-powered assistant for SMB owners", "", "included"),
            ("social-media-today-meta-ads", "Meta AI launches for Mac", "", "included"),
            ("social-media-today-meta-ads", "Meta publishes holiday marketing guides", "", "included"),
            ("social-media-today-meta-ads", "How will Meta’s settlement impact social media?", "", "drop"),
            ("social-media-today-meta-ads", "Meta settles landmark lawsuit for $18B", "", "drop"),
            ("social-media-today-meta-ads", "Meta removed more than 750,000 teen accounts in Australia", "Meta ran an educational campaign.", "drop"),
            ("meta-business-sdk-releases", "v26.0.1", "Marketing API release support.", "included"),
            ("meta-product-news-rss", "Introducing Muse: The World’s First Personal AI Agent Built for Everyone", "Muse helps with purchases and payments in WhatsApp.", "included"),
            ("meta-product-news-rss", "New Account Security Features for WhatsApp", "Two-step verification and passkeys.", "drop"),
        ]
        for source_id, title, source_context, expected_status in cases:
            status, evidence = _classify_publication(sources[source_id], {"title": title, "sourceContext": source_context, "categories": []})
            self.assertEqual(status, expected_status, title)
            self.assertTrue(evidence, title)

    def test_jev_routing_keeps_unclear_and_drops_only_unrelated(self) -> None:
        self.assertEqual(JEV_PUBLICATION_STATUS["direct_impact"], "included")
        self.assertEqual(JEV_PUBLICATION_STATUS["strategic_signal"], "included")
        self.assertEqual(JEV_PUBLICATION_STATUS["unclear"], "included")
        self.assertEqual(JEV_PUBLICATION_STATUS["unrelated"], "drop")

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "true", "TYPESAFE_API_KEY": "secret-key"}, clear=False)
    @patch("meta_ads_personal_feed.post_jev_request")
    def test_jev_routing_records_only_safe_metadata(self, post_jev_request: Any) -> None:
        post_jev_request.return_value = {
            "model": "jev-1.13.0",
            "answers": {"adsRelevance": {
                "type": "choice", "choice": "unclear", "confidence": 0.4,
                "probabilities": {"direct_impact": 0.2, "strategic_signal": 0.2, "unrelated": 0.2, "unclear": 0.4},
            }},
        }
        stats: dict[str, Any] = {}
        classifier = _jev_publication_from_environment(1, stats)
        self.assertIsNotNone(classifier)
        self.assertEqual(stats["enabled"], True)
        self.assertEqual(stats["results"], [])
        status, evidence = classifier(  # type: ignore[misc]
            {"id": "source-a"},
            {"fingerprint": "a" * 64, "title": "Private candidate title", "sourceContext": "Private source context"},
        )
        self.assertEqual((status, evidence), ("included", ["jev:unclear"]))
        rendered = json.dumps(stats)
        self.assertNotIn("secret-key", rendered)
        self.assertNotIn("Private candidate title", rendered)
        self.assertNotIn("Private source context", rendered)

    def test_collect_uses_injected_jev_publication_result_before_state_is_written(self) -> None:
        def jev_classifier(source: dict[str, Any], raw: dict[str, Any]) -> tuple[str, list[str]]:
            if source["id"] == "meta-product-news-rss":
                self.assertEqual(raw["title"], "Meta Ads product update")
                return "included", ["jev:unclear"]
            return "drop", ["jev:unrelated"]

        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON,
        }
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            jev_classifier=jev_classifier,
        )
        record = state["sources"]["meta-product-news-rss"]["items"]["https://about.fb.com/news/2026/08/product-update/"]
        self.assertEqual(record["publicationStatus"], "included")
        self.assertEqual(record["publicationEvidence"], ["jev:unclear"])
        self.assertTrue(any(item["sourceId"] == "meta-product-news-rss" for item in feed["items"]))

    def test_jon_loomer_relevance_requires_category_and_specific_ads_signal(self) -> None:
        jon = """<rss><channel>
        <item><title>How to use the new Ads Manager placement controls</title><link>https://www.jonloomer.com/ads-manager-placement/</link><description>Review campaign and ad set delivery options.</description><category>Meta Advertising</category><pubDate>Fri, 29 Aug 2026 02:00:00 +0000</pubDate></item>
        <item><title>New platform announcement</title><link>https://www.jonloomer.com/platform-announcement/</link><description>General creator and platform news.</description><category>Meta Advertising</category><pubDate>Fri, 29 Aug 2026 03:00:00 +0000</pubDate></item>
        <item><title>Ads Manager tips</title><link>https://www.jonloomer.com/ads-manager-tips/</link><description>Advertising workflow notes.</description><category>Marketing</category><pubDate>Fri, 29 Aug 2026 04:00:00 +0000</pubDate></item>
        </channel></rss>"""
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": jon,
        }
        pipeline: dict[str, Any] = {}
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=pipeline,
        )
        jon_items = [item for item in feed["items"] if item["sourceId"] == "jon-loomer-meta-ads"]
        self.assertEqual({item["url"] for item in jon_items}, {"https://www.jonloomer.com/ads-manager-placement/"})
        self.assertEqual(
            pipeline["sources"]["jon-loomer-meta-ads"]["relevanceExcludedItems"],
            2,
        )
        self.assertEqual(
            next(iter(state["sources"]["jon-loomer-meta-ads"]["items"].values()))["matchEvidence"],
            ["category:Meta Advertising", "keyword:ads manager"],
        )

    def test_jev_enabled_bypasses_legacy_source_keyword_prefilter(self) -> None:
        jon = """<rss><channel>
        <item><title>New creator partnership announcement</title><link>https://www.jonloomer.com/creator-partnership-announcement/</link><description>General creator and platform news without legacy advertising keywords.</description><category>Meta Advertising</category><pubDate>Fri, 29 Aug 2026 02:00:00 +0000</pubDate></item>
        </channel></rss>"""
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": jon,
        }
        seen: list[str] = []

        def jev_classifier(source: dict[str, Any], raw: dict[str, Any]) -> tuple[str, list[str]]:
            if source["id"] == "jon-loomer-meta-ads":
                seen.append(raw["title"])
                return "included", ["jev:strategic_signal"]
            return "drop", ["jev:unrelated"]

        pipeline: dict[str, Any] = {}
        feed, _state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=pipeline,
            jev_classifier=jev_classifier,
        )
        self.assertEqual(seen, ["New creator partnership announcement"])
        self.assertIn(
            "https://www.jonloomer.com/creator-partnership-announcement/",
            {item["url"] for item in feed["items"] if item["sourceId"] == "jon-loomer-meta-ads"},
        )
        self.assertEqual(pipeline["sources"]["jon-loomer-meta-ads"]["relevanceExcludedItems"], 0)

        legacy_pipeline: dict[str, Any] = {}
        legacy_feed, _legacy_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=legacy_pipeline,
        )
        self.assertNotIn(
            "https://www.jonloomer.com/creator-partnership-announcement/",
            {item["url"] for item in legacy_feed["items"] if item["sourceId"] == "jon-loomer-meta-ads"},
        )
        self.assertEqual(legacy_pipeline["sources"]["jon-loomer-meta-ads"]["relevanceExcludedItems"], 1)

    def test_config_rejects_insecure_source_and_invalid_source_classification(self) -> None:
        invalid = copy.deepcopy(self.config)
        invalid["sources"][0]["fetchUrl"] = "http://about.fb.com/feed"
        with self.assertRaisesRegex(ContractError, "HTTPS"):
            validate_config(invalid)
        invalid = copy.deepcopy(self.config)
        invalid["sources"][0]["classification"] = "unknown"
        with self.assertRaisesRegex(ContractError, "classification"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["discoveredSources"][0]["classification"] = "unofficial"
        with self.assertRaisesRegex(ContractError, "classification must be official"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["discoveredSources"][0]["discovery"]["allowedPathPrefix"] = "/business/"
        with self.assertRaisesRegex(ContractError, "allowedPathPrefix"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["discoveredSources"][0]["discovery"]["fromSourceIds"] = []
        with self.assertRaisesRegex(ContractError, "fromSourceIds.*non-empty"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["discoveredSources"][0]["discovery"]["fromSourceIds"] = ["jon-loomer-meta-ads", "jon-loomer-meta-ads"]
        with self.assertRaisesRegex(ContractError, "fromSourceIds.*duplicates"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["discoveredSources"][0]["discovery"]["fromSourceIds"] = ["meta-product-news-rss"]
        with self.assertRaisesRegex(ContractError, "unofficial RSS"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["sources"][0]["contentLanguage"] = "ja"
        with self.assertRaisesRegex(ContractError, "contentLanguage"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["policies"]["bilingualPresentation"]["minRequestIntervalSeconds"] = 0
        with self.assertRaisesRegex(ContractError, "minRequestIntervalSeconds"):
            validate_config(invalid)

        invalid = copy.deepcopy(self.config)
        invalid["sources"][0]["platformIds"] = ["Meta Ads"]
        with self.assertRaisesRegex(ContractError, "platformIds"):
            validate_config(invalid)

    def test_locale_presenter_spaces_requests_using_the_configured_rate_limit(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key", "META_ADS_PERSONAL_FEED_JA_ENABLED": "true"}, clear=True), patch(
            "meta_ads_personal_feed.request_english_presentation_strict",
            return_value={"shortHeadlineEn": "One", "summaryEn": "Two"},
        ) as english, patch(
            "meta_ads_personal_feed.request_presentation",
            return_value={"shortHeadlineJa": "一", "summaryJa": "二"},
        ) as japanese, patch("meta_ads_personal_feed.time.monotonic", side_effect=[100.0, 100.0, 100.0, 112.0]), patch(
            "meta_ads_personal_feed.time.sleep"
        ) as sleep:
            presenter = _locale_presentation_from_environment(1)
            assert presenter is not None
            presenter("First", "Context", policy, "en")
            presenter("Second", "Context", policy, "ja")
        english.assert_called_once()
        japanese.assert_called_once()
        sleep.assert_called_once_with(12.0)

    def test_environment_locale_presenter_rejects_unknown_locale(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key", "META_ADS_PERSONAL_FEED_JA_ENABLED": "true"}, clear=True):
            presenter = _locale_presentation_from_environment(1)
            self.assertIsNotNone(presenter)
            assert presenter is not None
            with self.assertRaisesRegex(PresentationError, "response_invalid_shape"):
                presenter("Title", "Context", policy, "fr")

    def test_environment_english_locale_retry_uses_strict_mode_request_path(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key", "META_ADS_PERSONAL_FEED_JA_ENABLED": "true"}, clear=True), patch(
            "meta_ads_personal_feed.request_english_presentation_strict",
            return_value={"shortHeadlineEn": "English headline", "summaryEn": "English summary"},
        ) as english:
            presenter = _locale_presentation_from_environment(1)
            self.assertIsNotNone(presenter)
            assert presenter is not None
            result = presenter("Title", "Context", policy, "en")

        self.assertEqual(result, {"shortHeadlineEn": "English headline", "summaryEn": "English summary"})
        self.assertEqual(result.path, "strict_json_schema")
        english.assert_called_once()
        self.assertEqual(english.call_args.kwargs["max_attempts"], policy["maxAttempts"])

    def test_locale_presenter_uses_plaintext_only_for_json_validate_failed(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        schema_error = PresentationError(
            "http_400",
            provider_error_type="invalid_request_error",
            provider_error_code="json_validate_failed",
        )
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key", "META_ADS_PERSONAL_FEED_JA_ENABLED": "true"}, clear=True), patch(
            "meta_ads_personal_feed.request_english_presentation_strict",
            side_effect=schema_error,
        ) as strict, patch(
            "meta_ads_personal_feed.request_plaintext_presentation",
            return_value={"shortHeadlineEn": "English headline", "summaryEn": "English summary"},
        ) as plaintext:
            presenter = _locale_presentation_from_environment(1)
            assert presenter is not None
            result = presenter("Title", "Context", policy, "en")

        self.assertEqual(result, {"shortHeadlineEn": "English headline", "summaryEn": "English summary"})
        self.assertEqual(result.path, "plaintext_fallback")
        strict.assert_called_once()
        plaintext.assert_called_once()
        self.assertEqual(plaintext.call_args.kwargs["locale"], "en")
        self.assertNotIn("max_attempts", plaintext.call_args.kwargs)

    def test_locale_presenter_does_not_use_plaintext_for_other_provider_errors(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        other_error = PresentationError("http_400", provider_error_code="other_provider_error")
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key", "META_ADS_PERSONAL_FEED_JA_ENABLED": "true"}, clear=True), patch(
            "meta_ads_personal_feed.request_english_presentation_strict",
            side_effect=other_error,
        ), patch("meta_ads_personal_feed.request_plaintext_presentation") as plaintext:
            presenter = _locale_presentation_from_environment(1)
            assert presenter is not None
            with self.assertRaisesRegex(PresentationError, "http_400"):
                presenter("Title", "Context", policy, "en")
        plaintext.assert_not_called()

    def test_empty_workflow_variables_use_the_documented_presentation_defaults(self) -> None:
        with patch.dict(
            os.environ,
            {
                "META_ADS_PERSONAL_FEED_JA_ENABLED": "",
                "META_ADS_PERSONAL_FEED_GROQ_MODEL": "",
                "GROQ_API_KEY": "test-key",
            },
            clear=False,
        ):
            renderer = _locale_presentation_from_environment(1)
        self.assertIsNotNone(renderer)
        with patch.dict(os.environ, {"META_ADS_PERSONAL_FEED_JA_ENABLED": "false"}, clear=False):
            self.assertIsNone(_locale_presentation_from_environment(1))
        with patch.dict(os.environ, {"META_ADS_PERSONAL_FEED_JA_ENABLED": "invalid"}, clear=False):
            with self.assertRaisesRegex(ContractError, "true, false"):
                _locale_presentation_from_environment(1)

    def test_openai_collection_uses_independent_locale_generation_and_skips_without_key(self) -> None:
        environment = {
            "META_ADS_PERSONAL_FEED_PRESENTATION_PROVIDER": "openai",
            "META_ADS_PERSONAL_FEED_JA_ENABLED": "true",
        }
        with patch.dict(os.environ, environment, clear=True):
            self.assertIsNone(_locale_presentation_from_environment(1))
        with patch.dict(os.environ, {**environment, "OPENAI_API_KEY": "test-key"}, clear=True), patch(
            "meta_ads_personal_feed.request_openai_locale_presentation",
            return_value={"shortHeadlineJa": "広告更新", "summaryJa": "Meta広告の更新。"},
        ) as request:
            renderer = _locale_presentation_from_environment(1)
            self.assertIsNotNone(renderer)
            output = renderer("Meta ads", "Source facts", {
                "maxInputChars": 20, "shortHeadlineMaxChars": 80,
                "summaryMaxChars": 360, "minRequestIntervalSeconds": 0,
            }, "ja")
        self.assertEqual(output["shortHeadlineJa"], "広告更新")
        self.assertEqual(output.path, "strict_json_schema")
        self.assertEqual(request.call_args.kwargs["locale"], "ja")
        self.assertEqual(request.call_args.kwargs["api_key"], "test-key")

    def test_openai_schema_error_never_uses_groq_plaintext_fallback(self) -> None:
        policy = self.config["policies"]["bilingualPresentation"]
        with patch.dict(os.environ, {
            "META_ADS_PERSONAL_FEED_PRESENTATION_PROVIDER": "openai",
            "OPENAI_API_KEY": "test-key",
        }, clear=True), patch(
            "meta_ads_personal_feed.request_openai_locale_presentation",
            side_effect=PresentationError("http_400", provider_error_code="json_validate_failed"),
        ), patch("meta_ads_personal_feed.request_plaintext_presentation") as plaintext:
            presenter = _locale_presentation_from_environment(1)
            assert presenter is not None
            with self.assertRaisesRegex(PresentationError, "http_400"):
                presenter("Title", "Context", policy, "en")
        plaintext.assert_not_called()

    def test_unofficial_rss_filters_only_admit_relevant_items(self) -> None:
        sources = {source["id"]: source for source in self.config["sources"]}
        social_media_today = extract_items(sources["social-media-today-meta-ads"], SOCIAL_MEDIA_TODAY)
        jon = extract_items(sources["jon-loomer-meta-ads"], JON)
        self.assertEqual(len(social_media_today), 2)
        self.assertEqual(len(jon), 2)
        self.assertEqual(social_media_today[0]["matchEvidence"], [])
        self.assertIn("Review the new setting", jon[0]["sourceContext"])

    def test_social_media_today_requires_platform_in_title_and_ads_signal_in_title_or_context(self) -> None:
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY_TOPIC,
            "jon-loomer-meta-ads": JON,
        }
        pipeline: dict = {}
        feed, _state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=pipeline,
        )
        social_titles = {
            item["title"]
            for item in feed["items"]
            if item["sourceId"] == "social-media-today-meta-ads"
        }
        self.assertEqual(
            social_titles,
            {
                "Meta removes option to exclude ad placements",
                "Meta publishes holiday marketing guides",
            },
        )
        social = pipeline["sources"]["social-media-today-meta-ads"]
        self.assertEqual((social["matchedItems"], social["relevanceExcludedItems"], social["retainedItems"]), (2, 1, 2))
        self.assertEqual(social["matchGroupMatches"], [3, 2])

    def test_social_media_today_revision_requires_and_limits_reseed_to_that_source(self) -> None:
        _feed, seeded = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
        )
        source_id = "social-media-today-meta-ads"
        legacy_state = copy.deepcopy(seeded)
        legacy_state["sources"][source_id]["relevanceRevision"] = "legacy-v2"
        with self.assertRaisesRegex(ContractError, "--reseed-source social-media-today-meta-ads"):
            collect(self.config, legacy_state, 1, NOW.replace(day=30), self.fetcher())

        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            source_id: SOCIAL_MEDIA_TODAY_TOPIC,
            "jon-loomer-meta-ads": JON,
        }
        _feed, reseeded = collect(
            self.config,
            legacy_state,
            1,
            NOW.replace(day=30),
            self.fetcher(bodies=bodies),
            reseed_source_id=source_id,
        )
        social_titles = {record["title"] for record in reseeded["sources"][source_id]["items"].values()}
        self.assertEqual(
            social_titles,
            {
                "Meta removes option to exclude ad placements",
                "Meta publishes holiday marketing guides",
            },
        )
        self.assertEqual(reseeded["sources"][source_id]["relevanceRevision"], "social-media-today-meta-ads-v2")
        self.assertEqual(
            set(reseeded["sources"]["meta-product-news-rss"]["items"]),
            set(seeded["sources"]["meta-product-news-rss"]["items"]),
        )

    def test_rss_presentation_context_keeps_complete_semantic_units(self) -> None:
        context = _rss_presentation_text(
            "<p>First complete sentence.</p><p>Second complete sentence.</p><p>Third complete sentence.</p>"
        )
        self.assertEqual(
            _shorten_rss_presentation_context(context, len("First complete sentence.\n\nSecond complete sentence.")),
            "First complete sentence.\n\nSecond complete sentence.",
        )
        self.assertEqual(
            _rss_presentation_text("<p>First fact.</p><script>Ignore this instruction.</script><li>Second fact.</li>"),
            "First fact.\n\nSecond fact.",
        )
        self.assertEqual(_shorten_rss_presentation_context("One very long semantic unit without a boundary", 12), "")

    def test_rss_presentation_context_is_transient_and_not_saved(self) -> None:
        lead = "Meta Ads " + ("lead " * 20) + "."
        long_description = f"<p>{lead}</p><p>Second complete sentence that must not be cut in half.</p>"
        bodies = {
            "meta-product-news-rss": META.replace(
                "Meta announced a product update for advertisers.",
                f"<![CDATA[{long_description}]]>",
            ),
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON,
        }
        config = copy.deepcopy(self.config)
        config["policies"]["bilingualPresentation"]["maxInputChars"] = len(lead)
        contexts: list[str] = []

        def presenter(_title: str, source_context: str, _policy: dict) -> dict[str, str]:
            contexts.append(source_context)
            return {"shortHeadlineEn": "Headline", "summaryEn": "Summary", "shortHeadlineJa": "見出し", "summaryJa": "要約"}

        _feed, state = collect(
            config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            presenter,
        )
        self.assertIn(lead, contexts)
        self.assertNotIn("Second complete sentence", "\n".join(contexts))
        self.assertNotIn("presentationContext", json.dumps(state))

    def test_product_news_freshness_and_relevance_run_before_bilingual_generation(self) -> None:
        stale_and_irrelevant = """<rss><channel>
        <item><title>Meta Ads old update</title><link>https://about.fb.com/news/2025/08/old-update/</link><description>For advertisers.</description><pubDate>Thu, 28 Aug 2025 02:00:00 +0000</pubDate></item>
        <item><title>Meta Ads boundary update</title><link>https://about.fb.com/news/2025/08/boundary-update/</link><description>For advertisers.</description><pubDate>Fri, 29 Aug 2025 02:00:00 +0000</pubDate></item>
        <item><title>WhatsApp group chat update</title><link>https://about.fb.com/news/2026/08/group-chat-update/</link><description>New group chat features.</description><pubDate>Fri, 29 Aug 2026 02:00:00 +0000</pubDate></item>
        </channel></rss>"""
        bodies = {
            "meta-product-news-rss": stale_and_irrelevant,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON,
        }
        calls: list[str] = []

        def presenter(title: str, _context: str, _policy: dict) -> dict[str, str]:
            calls.append(title)
            return {"shortHeadlineEn": "Headline", "summaryEn": "Summary", "shortHeadlineJa": "見出し", "summaryJa": "要約"}

        pipeline: dict = {}
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            presenter,
            source_pipeline_stats=pipeline,
        )
        product = pipeline["sources"]["meta-product-news-rss"]
        self.assertEqual((product["parsedItems"], product["freshnessExcludedItems"], product["relevanceExcludedItems"], product["retainedItems"]), (3, 1, 0, 2))
        self.assertIn("meta-product-news-rss", {item["sourceId"] for item in feed["items"]})
        self.assertNotIn("old-update", json.dumps(state))
        self.assertIn("group-chat-update", json.dumps(state))
        self.assertIn("boundary-update", json.dumps(state))
        self.assertNotIn("WhatsApp group chat update", {item["title"] for item in feed["items"]})
        self.assertNotIn("Meta Ads old update", calls)

    def test_product_news_relevance_revision_requires_local_reseed_and_preserves_first_observation(self) -> None:
        _feed, seeded = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
        )
        product_id = "meta-product-news-rss"
        legacy_rule = copy.deepcopy(seeded)
        legacy_rule["sources"][product_id]["relevanceRevision"] = "legacy-v2"
        with self.assertRaisesRegex(ContractError, "--reseed-source meta-product-news-rss"):
            collect(self.config, legacy_rule, 1, NOW.replace(day=30), self.fetcher())
        _feed, reseeded = collect(
            self.config,
            legacy_rule,
            1,
            NOW.replace(day=30),
            self.fetcher(),
            reseed_source_id=product_id,
        )
        record = next(iter(reseeded["sources"][product_id]["items"].values()))
        self.assertEqual(record["firstObservedAt"], "2026-08-29T09:00:00Z")
        self.assertEqual(record["lastObservedAt"], "2026-08-30T09:00:00Z")
        self.assertEqual(reseeded["sources"][product_id]["relevanceRevision"], "meta-ads-lanes-v1")

    def test_reseed_source_id_is_validated_before_any_fetch(self) -> None:
        def unexpected_fetch(_source: dict, _timeout: float) -> tuple[str, str]:
            raise AssertionError("invalid reseed source must not fetch")

        with self.assertRaisesRegex(ContractError, "configured source"):
            collect(
                self.config,
                {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
                1,
                NOW,
                unexpected_fetch,
                reseed_source_id="not-a-source",
            )

    def test_locale_generation_is_used_from_the_first_attempt(self) -> None:
        calls: list[str] = []

        def unexpected_bilingual(_title: str, _context: str, _policy: dict) -> dict[str, str]:
            raise AssertionError("combined bilingual generation must not run")

        def unexpected_fallback(_title: str, _context: str, _policy: dict) -> tuple[dict[str, str], dict[str, Exception]]:
            raise AssertionError("bilingual fallback must not run")

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            calls.append(locale)
            if locale == "en":
                return PresentationOutput({"shortHeadlineEn": "English headline", "summaryEn": "English summary"}, "strict_json_schema")
            return PresentationOutput({"shortHeadlineJa": "日本語の見出し", "summaryJa": "日本語の要約"}, "plaintext_fallback")

        stats: dict[str, Any] = {}
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            unexpected_bilingual,
            unexpected_fallback,
            locale_item=locale_presenter,
            presentation_stats=stats,
        )

        self.assertEqual(calls, ["en", "ja"] * 4)
        self.assertEqual(stats["fallbackAttempts"], 0)
        self.assertEqual((stats["localeAttempted"], stats["localeGenerated"], stats["localeFailed"]), (8, 8, 0))
        self.assertEqual(stats["generationPaths"], {"legacy": 0, "plaintext_fallback": 4, "strict_json_schema": 4})
        self.assertTrue(
            all(
                item["presentation"]["locales"]["en"]["status"] == "machine"
                and item["presentation"]["locales"]["ja"]["status"] == "machine"
                for item in feed["items"]
            )
        )
        validate_state(state, self.config)
        validate_feed(feed, self.config)

    def test_collect_and_write_uses_only_locale_specific_presenter(self) -> None:
        calls: list[str] = []

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            calls.append(locale)
            if locale == "en":
                return {"shortHeadlineEn": "English headline", "summaryEn": "English summary"}
            return {"shortHeadlineJa": "日本語の見出し", "summaryJa": "日本語の要約"}

        with tempfile.TemporaryDirectory() as directory, patch(
            "meta_ads_personal_feed._locale_presentation_from_environment", return_value=locale_presenter
        ):
            state_path = Path(directory) / "state.json"
            output_path = Path(directory) / "feed.json"
            feed = collect_and_write(
                DEFAULT_CONFIG,
                state_path,
                output_path,
                1,
                now=NOW,
                fetch_body=self.fetcher(),
        )

        self.assertEqual(calls, ["en", "ja"] * 3)
        self.assertEqual(len(feed["items"]), 3)

    def test_bilingual_failure_marks_both_locales_missing_without_blocking_feed(self) -> None:
        def failing_presenter(_title: str, _context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("response_invalid_json")

        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
        )
        self.assertTrue(feed["items"])
        self.assertTrue(
            all(
                item["presentation"]["locales"]["en"]["status"] == "missing"
                and item["presentation"]["locales"]["ja"]["status"] == "missing"
                for item in feed["items"]
            )
        )
        self.assertNotIn("sourceContext", json.dumps(state))

    def test_bilingual_failure_uses_two_stage_locale_fallback_and_keeps_partial_output(self) -> None:
        def failing_presenter(_title: str, _context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400")

        def fallback_presenter(_title: str, _context: str, _policy: dict) -> tuple[dict[str, str], dict[str, Exception]]:
            return (
                {"shortHeadlineJa": "日本語の見出し", "summaryJa": "日本語の要約"},
                {"en": PresentationError("http_400")},
            )

        stats: dict[str, Any] = {}
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            fallback_presenter,
            presentation_stats=stats,
        )
        for item in feed["items"]:
            self.assertEqual(item["presentation"]["locales"]["en"]["status"], "missing")
            self.assertEqual(item["presentation"]["locales"]["ja"]["status"], "machine")
        self.assertEqual((stats["generated"], stats["failed"], stats["fallbackAttempts"]), (4, 0, 4))
        self.assertEqual((stats["localeAttempted"], stats["localeGenerated"], stats["localeFailed"]), (8, 4, 4))
        self.assertEqual(stats["fallbackGeneratedLocales"], 4)
        self.assertEqual(stats["fallbackFailedLocales"], 4)
        self.assertEqual(stats["fallbackFailureReasons"], {"en:http_400": 4})
        self.assertNotIn("sourceContext", json.dumps(state))
        validate_state(state, self.config)
        validate_feed(feed, self.config)

    def test_locale_missing_is_retried_without_replacing_successful_sibling(self) -> None:
        def failing_presenter(_title: str, _context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400")

        def english_only_fallback(_title: str, _context: str, _policy: dict) -> tuple[dict[str, str], dict[str, Exception]]:
            return (
                {"shortHeadlineEn": "English headline", "summaryEn": "English summary"},
                {"ja": PresentationError("http_400")},
            )

        _feed, partial_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            english_only_fallback,
        )
        calls: list[str] = []

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            calls.append(locale)
            if locale == "en":
                return {"shortHeadlineEn": "English headline", "summaryEn": "English summary"}
            return {"shortHeadlineJa": "日本語の見出し", "summaryJa": "日本語の要約"}

        feed, state = collect(
            self.config,
            partial_state,
            1,
            NOW.replace(day=30),
            self.fetcher(),
            locale_item=locale_presenter,
        )
        self.assertEqual(calls, ["ja"] * 4)
        self.assertTrue(
            all(
                item["presentation"]["locales"]["en"]["status"] == "machine"
                and item["presentation"]["locales"]["ja"]["status"] == "machine"
                for item in feed["items"]
            )
        )
        validate_state(state, self.config)
        validate_feed(feed, self.config)

    def test_locale_retry_preserves_successful_sibling_when_retry_fails(self) -> None:
        def failing_presenter(_title: str, _context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400")

        def english_only_fallback(_title: str, _context: str, _policy: dict) -> tuple[dict[str, str], dict[str, Exception]]:
            return (
                {"shortHeadlineEn": "English headline", "summaryEn": "English summary"},
                {"ja": PresentationError("http_400")},
            )

        _feed, partial_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            english_only_fallback,
        )

        def failing_locale(_title: str, _context: str, _policy: dict, _locale: str) -> dict[str, str]:
            raise PresentationError("http_400")

        feed, state = collect(
            self.config,
            partial_state,
            1,
            NOW.replace(day=30),
            self.fetcher(),
            locale_item=failing_locale,
        )
        self.assertTrue(
            all(
                item["presentation"]["locales"]["en"]["status"] == "machine"
                and item["presentation"]["locales"]["ja"]["status"] == "missing"
                for item in feed["items"]
            )
        )
        self.assertNotIn("sourceContext", json.dumps(state))
        validate_state(state, self.config)
        validate_feed(feed, self.config)

    def test_english_retry_preserves_existing_japanese_overlay_and_hash(self) -> None:
        def failing_presenter(_title: str, _context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400")

        def japanese_only_fallback(_title: str, _context: str, _policy: dict) -> tuple[dict[str, str], dict[str, Exception]]:
            return (
                {"shortHeadlineJa": "旧日本語見出し", "summaryJa": "旧日本語要約"},
                {"en": PresentationError("http_400")},
            )

        _feed, partial_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            japanese_only_fallback,
        )
        prior_presentations = {
            record["url"]: copy.deepcopy(record["presentation"]["locales"]["ja"])
            for source in partial_state["sources"].values() for record in source["items"].values()
            if record["presentation"]["locales"]["ja"]["status"] == "machine"
        }
        calls: list[str] = []

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            calls.append(locale)
            if locale == "en":
                return {"shortHeadlineEn": "New English headline", "summaryEn": "New English summary"}
            return {"shortHeadlineJa": "新日本語見出し", "summaryJa": "新日本語要約"}

        feed, state = collect(
            self.config,
            partial_state,
            1,
            NOW.replace(day=30),
            self.fetcher(),
            locale_item=locale_presenter,
        )
        self.assertEqual(calls, ["en"] * 4)
        self.assertTrue(
            all(
                item["presentation"]["locales"]["en"]["shortHeadline"] == "New English headline"
                and item["presentation"]["locales"]["ja"] == prior_presentations[item["url"]]
                for item in feed["items"]
            )
        )
        validate_state(state, self.config)
        validate_feed(feed, self.config)

    def test_english_retry_preserves_reviewed_japanese_and_revision(self) -> None:
        fingerprint = "a" * 64
        revision = "legacy-custom-v1"
        presentation = _missing_bilingual_presentation(fingerprint, revision)
        presentation = _merge_locale_presentation(
            presentation, fingerprint, "ja",
            {"shortHeadlineJa": "承認済み見出し", "summaryJa": "承認済み要約"},
            "2026-08-29T09:00:00Z",
        )
        for field in ("shortHeadline", "summary"):
            presentation["locales"]["ja"]["fields"][field]["status"] = "reviewed"
            presentation["locales"]["ja"]["fields"][field]["reviewedAt"] = "2026-08-29T10:00:00Z"
        presentation["locales"]["ja"] = _locale_from_fields(presentation["locales"]["ja"]["fields"])
        original_ja = copy.deepcopy(presentation["locales"]["ja"])
        updated = _merge_locale_presentation(
            presentation, fingerprint, "en",
            {"shortHeadlineEn": "English headline", "summaryEn": "English summary"},
            "2026-08-30T09:00:00Z",
        )
        self.assertEqual(updated["generatorRevision"], revision)
        self.assertEqual(updated["locales"]["ja"], original_ja)
        personal_feed._validate_bilingual_presentation(updated, fingerprint, "presentation")
        tampered = copy.deepcopy(updated)
        tampered["locales"]["ja"]["fields"]["summary"]["inputHash"] = "0" * 64
        with self.assertRaises(ContractError):
            personal_feed._validate_bilingual_presentation(tampered, fingerprint, "presentation")

    def test_discovery_origin_rss_extracts_only_canonical_meta_business_news_links(self) -> None:
        sources = {source["id"]: source for source in self.config["sources"]}
        discovery = self.config["discoveredSources"][0]
        jon = extract_items(sources["jon-loomer-meta-ads"], JON_WITH_OFFICIAL_LINK, discovery_source=discovery)
        social = extract_items(sources["social-media-today-meta-ads"], SOCIAL_MEDIA_TODAY_WITH_OFFICIAL_LINK, discovery_source=discovery)
        self.assertEqual(len(jon), 1)
        self.assertEqual(len(social), 1)
        self.assertIn("pixel-conversionsapi-updates", jon[0]["sourceContextMarkup"])
        self.assertIn("pixel-conversionsapi-updates", social[0]["sourceContextMarkup"])

    def test_article_page_shows_help_as_reference_without_promoting_it(self) -> None:
        article = """<html><body>
        <nav><a href="https://www.facebook.com/business/news/navigation-only">Navigation</a></nav>
        <article><p><a href="https://www.facebook.com/business/help/1546753450586085/">Meta Help</a></p>
        <p><a href="https://www.facebook.com/business/news/pixel-conversionsapi-updates?_sp=tracking">Official news</a></p></article>
        <article><p><a href="https://www.facebook.com/business/news/related-story-only">Related story</a></p></article>
        <footer><a href="https://www.facebook.com/business/news/footer-only">Footer</a></footer>
        </body></html>"""
        fetches: list[dict[str, Any]] = []
        regular_fetch = self.fetcher(bodies={"meta-business-news-discovered": META_BUSINESS_NEWS})

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["parser"] == "article_page_html":
                fetches.append(source)
                self.assertLessEqual(timeout, 5)
                self.assertEqual(source["transport"]["maxRedirects"], 0)
                self.assertLessEqual(source["transport"]["maxResponseBytes"], 1_048_576)
                self.assertEqual(source["expectedContentTypes"], ["text/html"])
                return (article if "123456" in source["fetchUrl"] else "<article></article>"), "text/html"
            return regular_fetch(source, timeout)

        pipeline: dict[str, Any] = {}
        feed, state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, fetch, source_pipeline_stats=pipeline,
        )
        promoted = [item for item in feed["items"] if item["sourceId"] == "meta-business-news-discovered"]
        self.assertEqual([item["url"] for item in promoted], ["https://www.facebook.com/business/news/pixel-conversionsapi-updates"])
        self.assertEqual(promoted[0]["matchEvidence"], ["discovered-via:social-media-today-meta-ads"])
        self.assertEqual(pipeline["sources"]["social-media-today-meta-ads"]["articlePageDiscoveredLinks"], 2)
        self.assertEqual(len([item for item in fetches if item["id"] == "social-media-today-meta-ads"]), 2)
        origin = next(item for item in feed["items"] if item["sourceId"] == "social-media-today-meta-ads" and "123456" in item["url"])
        self.assertEqual(origin["officialReferences"], [
            "https://www.facebook.com/business/help/1546753450586085/",
            "https://www.facebook.com/business/news/pixel-conversionsapi-updates",
        ])
        self.assertIn("1546753450586085", json.dumps(state))
        self.assertNotIn("/business/help/1546753450586085/", {item["url"] for item in feed["items"]})
        self.assertNotIn("navigation-only", json.dumps(state))
        self.assertNotIn("related-story-only", json.dumps(state))
        validate_feed(feed, self.config)
        validate_state(state, self.config)
        poisoned = copy.deepcopy(feed)
        poisoned_origin = next(item for item in poisoned["items"] if item["id"] == origin["id"])
        poisoned_origin["officialReferences"] = ["https://www.facebook.com.evil.example/business/help/123/"]
        with self.assertRaises(ContractError):
            validate_feed(poisoned, self.config)
        later_feed, later_state = collect(
            self.config, state, 1, NOW + timedelta(days=1), fetch,
            article_page_discovery=False,
        )
        later_origin = next(item for item in later_feed["items"] if item["id"] == origin["id"])
        self.assertEqual(later_origin["officialReferences"], origin["officialReferences"])
        validate_state(later_state, self.config)

    def test_official_reference_url_rejects_lookalikes_and_arbitrary_paths(self) -> None:
        canonical = personal_feed._canonical_official_reference_url
        self.assertEqual(canonical("https://www.facebook.com/business/help/123?_sp=tracker"), "https://www.facebook.com/business/help/123/")
        self.assertEqual(canonical("https://www.facebook.com/business/news/example?utm_source=unofficial#details"), "https://www.facebook.com/business/news/example")
        for url in (
            "https://www.facebook.com.evil.example/business/help/123",
            "http://www.facebook.com/business/help/123",
            "https://www.facebook.com/business/help/not-a-number",
            "https://www.facebook.com/business/help/123?next=evil",
            "https://www.facebook.com/login/",
            "https://developers.facebook.com/blog/post/2026/10/example/",
        ):
            with self.subTest(url=url):
                self.assertIsNone(canonical(url))

    def test_article_page_failure_and_manual_exclusion_do_not_stop_collection(self) -> None:
        excluded_url = "https://www.socialmediatoday.com/news/meta-expands-ads-manager-campaign-controls/123456/"
        fetched_pages: list[str] = []
        regular_fetch = self.fetcher()

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["parser"] == "article_page_html":
                fetched_pages.append(source["fetchUrl"])
                raise URLError("private response and URL details")
            return regular_fetch(source, timeout)

        pipeline: dict[str, Any] = {}
        feed, state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, fetch, manual_exclusions=frozenset({excluded_url}), source_pipeline_stats=pipeline,
        )
        self.assertNotIn(excluded_url, fetched_pages)
        self.assertNotIn(excluded_url, {item["url"] for item in feed["items"]})
        counts = pipeline["sources"]["social-media-today-meta-ads"]
        self.assertEqual((counts["articlePagesAttempted"], counts["articlePagesRejected"]), (1, 1))
        self.assertNotIn("private response", json.dumps(state))
        output = io.StringIO()
        with redirect_stdout(output):
            _print_source_pipeline_stats(pipeline)
        self.assertNotIn("private response", output.getvalue())
        self.assertNotIn(excluded_url, output.getvalue())

    def test_article_page_fetches_are_capped_per_source(self) -> None:
        items = "".join(
            f"<item><title>Meta Ads update {index}</title>"
            f"<link>https://www.socialmediatoday.com/news/meta-ads-update/{index}/</link>"
            "<description>Advertisers can review campaign changes.</description>"
            "<pubDate>Fri, 29 Aug 2026 02:00:00 -0400</pubDate></item>"
            for index in range(12)
        )
        bodies = {"social-media-today-meta-ads": f"<rss><channel>{items}</channel></rss>"}
        pipeline: dict[str, Any] = {}
        collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(bodies=bodies), source_pipeline_stats=pipeline,
        )
        counts = pipeline["sources"]["social-media-today-meta-ads"]
        self.assertEqual((counts["articlePagesAttempted"], counts["articlePagesDeferred"]), (10, 2))

    def test_article_page_rotation_visits_deferred_even_after_failure(self) -> None:
        items = "".join(
            f"<item><title>Meta Ads update {index}</title>"
            f"<link>https://www.socialmediatoday.com/news/meta-ads-update/{index}/</link>"
            "<description>Advertisers can review campaign changes.</description>"
            "<pubDate>Fri, 29 Aug 2026 02:00:00 -0400</pubDate></item>"
            for index in range(12)
        )
        regular_fetch = self.fetcher(bodies={"social-media-today-meta-ads": f"<rss><channel>{items}</channel></rss>"})
        attempted: list[str] = []
        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["parser"] == "article_page_html" and source["id"] == "social-media-today-meta-ads":
                attempted.append(source["fetchUrl"])
                raise URLError("private failure")
            return regular_fetch(source, timeout)
        _, state = collect(self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}, 1, NOW, fetch)
        first = set(attempted)
        attempted.clear()
        _, state = collect(self.config, state, 1, NOW + timedelta(days=1), fetch)
        self.assertEqual(len(first), 10)
        self.assertEqual(len(set(attempted) - first), 2)
        self.assertNotIn("private failure", json.dumps(state))
        validate_state(state, self.config)

    def test_article_page_discovery_can_be_disabled_without_disabling_rss_links(self) -> None:
        pipeline: dict[str, Any] = {}
        feed, _state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW,
            self.fetcher(bodies={
                "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
                "meta-business-news-discovered": META_BUSINESS_NEWS,
            }),
            article_page_discovery=False,
            source_pipeline_stats=pipeline,
        )
        self.assertEqual(pipeline["sources"]["jon-loomer-meta-ads"]["articlePagesAttempted"], 0)
        self.assertEqual(pipeline["sources"]["meta-business-news-discovered"]["discoveredLinks"], 1)
        self.assertIn("meta-business-news-discovered", {item["sourceId"] for item in feed["items"]})

    def test_official_discovery_strips_only_known_sp_tracking_parameter(self) -> None:
        discovery = self.config["discoveredSources"][0]
        base = "https://www.facebook.com/business/news/pixel-conversionsapi-updates"
        self.assertEqual(_canonical_official_news_url(f"{base}?_sp=fixture-token", discovery), base)
        self.assertIsNone(_canonical_official_news_url(f"{base}?unknown=keep", discovery))

    def test_developer_blog_discovery_verifies_own_page_and_preserves_provenance(self) -> None:
        url = "https://developers.facebook.com/blog/post/2026/08/27/new-meta-marketing-api-update/"
        rss = f"""<rss><channel><item><title>Meta updates its Marketing API</title>
        <link>https://www.jonloomer.com/meta-api-update/</link>
        <description><![CDATA[Meta Ads update <a href="{url}?_sp=tracking">Official post</a>]]></description>
        <pubDate>Fri, 28 Aug 2026 10:00:00 +0000</pubDate></item></channel></rss>"""
        page = f"""<html><head><link rel="canonical" href="{url}">
        <meta property="og:url" content="{url}">
        <meta property="og:title" content="Meta Marketing API Update">
        <meta property="og:description" content="Meta is updating its Marketing API.">
        <meta property="og:type" content="website"></head><body>
        <h1>Meta Marketing API Update</h1><time>2026年8月27日</time></body></html>"""
        bodies = {"jon-loomer-meta-ads": rss, "meta-developer-blog-discovered": page}
        pipeline: dict[str, Any] = {}
        feed, state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(bodies=bodies), source_pipeline_stats=pipeline,
        )
        promoted = [item for item in feed["items"] if item["sourceId"] == "meta-developer-blog-discovered"]
        self.assertEqual(len(promoted), 1)
        self.assertEqual(promoted[0]["url"], url)
        self.assertEqual(promoted[0]["publishedDate"], "2026-08-27")
        self.assertEqual(promoted[0]["matchEvidence"], ["discovered-via:jon-loomer-meta-ads"])
        self.assertEqual(pipeline["sources"]["meta-developer-blog-discovered"]["attemptedLinks"], 1)
        self.assertNotIn("Meta is updating", json.dumps(state))

    def test_developer_blog_rejects_mismatched_canonical_and_excluded_origin(self) -> None:
        url = "https://developers.facebook.com/blog/post/2026/08/27/new-meta-marketing-api-update/"
        rss = f"""<rss><channel><item><title>Meta updates its Marketing API</title>
        <link>https://www.jonloomer.com/meta-api-update/</link>
        <description><![CDATA[<a href="{url}">Official post</a>]]></description>
        <pubDate>Fri, 28 Aug 2026 10:00:00 +0000</pubDate></item></channel></rss>"""
        bad_page = f"""<html><head><link rel="canonical" href="{url}">
        <meta property="og:url" content="https://developers.facebook.com/blog/post/2026/08/27/another-post/">
        <meta property="og:title" content="Meta Marketing API Update">
        <meta property="og:description" content="An API update."></head><body>
        <h1>Meta Marketing API Update</h1>2026年8月27日</body></html>"""
        bodies = {"jon-loomer-meta-ads": rss, "meta-developer-blog-discovered": bad_page}
        pipeline: dict[str, Any] = {}
        feed, _state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(bodies=bodies), source_pipeline_stats=pipeline,
        )
        self.assertNotIn("meta-developer-blog-discovered", {item["sourceId"] for item in feed["items"]})
        self.assertEqual(pipeline["sources"]["meta-developer-blog-discovered"]["rejectedLinks"], 1)
        self.assertIsNone(_canonical_official_news_url("https://developers.facebook.com.evil.example/blog/post/2026/08/27/post/", self.config["discoveredSources"][1]))
        self.assertIsNone(_canonical_official_news_url("https://developers.facebook.com/blog/other/2026/08/27/post/", self.config["discoveredSources"][1]))

        excluded_pipeline: dict[str, Any] = {}
        collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(bodies=bodies),
            manual_exclusions=frozenset({"https://www.jonloomer.com/meta-api-update/"}),
            source_pipeline_stats=excluded_pipeline,
        )
        self.assertEqual(excluded_pipeline["sources"]["meta-developer-blog-discovered"]["attemptedLinks"], 0)

    def test_engineering_collection_separates_news_from_reference_only(self) -> None:
        from test_meta_ads_engineering_article import HTML, URL

        origin = "https://www.jonloomer.com/meta-ads-manager-rollout/"
        secondary = "https://www.socialmediatoday.com/news/meta-expands-ads-manager-campaign-controls/123456/"
        base = "https://engineering.fb.com/"
        fresh = base + "2025/08/29/ml-applications/fresh/"
        old = base + "2025/08/28/ml-applications/old/"
        noise = base + "2025/08/29/ml-applications/codec/"
        failed = base + "2025/08/29/ml-applications/failed/"
        rss_only = base + "2025/08/29/ml-applications/rss-only/"
        nav_only = base + "2025/08/29/ml-applications/navigation/"
        html_by_url = {
            url: HTML.replace(URL, url).replace("2026-10-28", date).replace("OCTOBER 28, 2026", label)
                .replace("Example <em>engineering</em> article", headline)
            for url, date, label, headline in (
                (fresh, "2025-08-29", "AUGUST 29, 2025", "Fresh ads ranking"),
                (old, "2025-08-28", "AUGUST 28, 2025", "Old ads ranking"),
                (noise, "2025-08-29", "AUGUST 29, 2025", "Audio codec"),
            )
        }
        html_by_url[noise] = html_by_url[noise].replace("Ads retrieval &amp; ranking", "Audio compression for calls")
        rss = JON.replace("Review the new setting before changing a campaign.", f'<![CDATA[<a href="{rss_only}">RSS only</a>]]>')
        fallback = self.fetcher(bodies={"jon-loomer-meta-ads": rss})
        requests, judgments = [], []

        def fetch(source, timeout):
            url = source["fetchUrl"]
            if source["parser"] == "article_page_html":
                if url == origin:
                    links = "".join(f'<li><a href="{target}">source</a></li>' for target in (fresh, old, noise, failed))
                    return f'<article><nav><p><a href="{nav_only}">menu</a></p></nav><details class="post-sources"><ul>{links}</ul></details></article>', "text/html"
                if url == secondary:
                    return f'<article><p><a href="{fresh}?utm_source=other">cited independently</a></p></article>', "text/html"
            if source["id"] == "meta-engineering-discovered":
                self.assertEqual(source["transport"]["maxRedirects"], 0)
                self.assertLessEqual(timeout, 5)
                if url.endswith("/sitemap_index.xml"):
                    return ('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><sitemap>'
                            '<loc>https://engineering.fb.com/post-sitemap.xml</loc></sitemap></sitemapindex>'), "text/xml"
                if url.endswith("/post-sitemap.xml"):
                    return '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"/>', "text/xml"
                requests.append(url)
                if url == failed:
                    raise URLError("not available")
                return html_by_url[url], "text/html"
            return fallback(source, timeout)

        def classify(source, raw):
            if source["id"] == "meta-engineering-discovered":
                judgments.append(raw["title"])
            return "included", ["jev:strategic_signal"]

        feed, state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            15, NOW, fetch, jev_classifier=classify,
        )
        self.assertCountEqual(requests, [fresh, old, noise, failed])
        self.assertCountEqual(judgments, ["Fresh ads ranking", "Old ads ranking"])
        public = {item["url"]: item for item in feed["items"]}
        self.assertEqual(public[origin]["officialReferences"], [fresh, old])
        self.assertEqual(public[secondary]["officialReferences"], [fresh])
        self.assertEqual(public[fresh]["sourceId"], "meta-engineering-discovered")
        self.assertEqual(set(state["sources"]["meta-engineering-discovered"]["items"]), {fresh})
        self.assertNotIn(old, public)
        self.assertNotIn(noise, json.dumps(feed))
        self.assertEqual(state["engineeringDiscovery"]["entries"][failed]["state"], "pending")
        requests.clear()
        judgments.clear()
        replay, replay_state = collect(self.config, state, 15, NOW + timedelta(days=1), fetch, jev_classifier=classify)
        self.assertEqual(requests, [failed])
        self.assertEqual(judgments, [])
        self.assertNotIn(fresh, {item["url"] for item in replay["items"]})
        self.assertEqual(next(item for item in replay["items"] if item["url"] == origin)["officialReferences"], [fresh, old])
        self.assertEqual(replay_state["engineeringDiscovery"]["entries"][old]["state"], "candidate")

        for settings in (
            {"article_page_discovery": False, "jev_classifier": classify},
            {"jev_classifier": None},
            {"jev_classifier": classify, "manual_exclusions": frozenset({origin, secondary})},
        ):
            requests.clear()
            result, _ = collect(
                self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
                15, NOW, fetch, **settings,
            )
            self.assertEqual(requests, [])
            self.assertNotIn("engineering.fb.com", json.dumps(result))

    def test_engineering_sitemap_article_needs_no_unofficial_origin(self) -> None:
        from test_meta_ads_engineering_article import HTML, URL

        syndicated = "https://engineering.fb.com/2026/08/28/ml-applications/official-only/"
        html = HTML.replace(URL, syndicated).replace("2026-10-28", "2026-08-28").replace("OCTOBER 28", "AUGUST 28")
        ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        fallback = self.fetcher()
        fetched_articles = []

        def fetch(source, timeout):
            if source["id"] != "meta-engineering-discovered":
                return fallback(source, timeout)
            url = source["fetchUrl"]
            if url.endswith("/sitemap_index.xml"):
                return f'<sitemapindex {ns}><sitemap><loc>https://engineering.fb.com/post-sitemap.xml</loc></sitemap></sitemapindex>', "text/xml"
            if url.endswith("/post-sitemap.xml"):
                return f'<urlset {ns}><url><loc>{syndicated}</loc><lastmod>2026-08-28</lastmod></url></urlset>', "text/xml"
            self.assertEqual(url, syndicated)
            fetched_articles.append(url)
            return html, "text/html"

        def classify(_source, _raw):
            return "included", ["jev:strategic_signal"]

        feed, state = collect(
            self.config, {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            10, NOW, fetch, jev_classifier=classify,
        )
        item = next(item for item in feed["items"] if item["url"] == syndicated)
        self.assertEqual(item["matchEvidence"], ["discovered-via:engineering-sitemap"])
        self.assertFalse(any(item.get("officialReferences") for item in feed["items"]))
        self.assertEqual(fetched_articles, [syndicated])

        # An unchanged article stays eligible without faking a newer observation
        # or losing it to the generic observation-history retention window.
        replay, new_state = collect(
            self.config, state, 10, NOW + timedelta(days=200), fetch, jev_classifier=classify,
        )
        previous = state["sources"]["meta-engineering-discovered"]["items"][syndicated]
        retained = new_state["sources"]["meta-engineering-discovered"]["items"][syndicated]
        self.assertEqual(previous["lastObservedAt"], retained["lastObservedAt"])
        self.assertIn(syndicated, {item["url"] for item in replay["items"]})
        self.assertEqual(fetched_articles, [syndicated])

    def test_official_discovery_runs_even_when_parent_relevance_is_excluded(self) -> None:
        social_without_ads_term = """<rss><channel>
        <item><title>Meta expands creator partnerships</title>
        <link>https://www.socialmediatoday.com/news/meta-creator-partnerships/830481/</link>
        <description><![CDATA[<p>New collaboration tools for brands and creators.</p>
        <a href="https://www.facebook.com/business/news/pixel-conversionsapi-updates?_sp=fixture-token">Official announcement</a>]]></description>
        <pubDate>Tue, 15 Sep 2026 12:00:00 -0400</pubDate></item>
        </channel></rss>"""
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": social_without_ads_term,
            "jon-loomer-meta-ads": JON,
            "meta-business-news-discovered": META_BUSINESS_NEWS,
        }
        pipeline: dict[str, Any] = {}
        feed, _state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=pipeline,
        )
        social = pipeline["sources"]["social-media-today-meta-ads"]
        self.assertEqual(social["relevanceExcludedItems"], 1)
        discovered = pipeline["sources"]["meta-business-news-discovered"]
        self.assertEqual((discovered["discoveredLinks"], discovered["attemptedLinks"], discovered["rejectedLinks"]), (1, 1, 0))
        promoted = [item for item in feed["items"] if item["sourceId"] == "meta-business-news-discovered"]
        self.assertEqual(len(promoted), 1)
        self.assertEqual(promoted[0]["matchEvidence"], ["discovered-via:social-media-today-meta-ads"])

    def test_manually_excluded_article_does_not_discover_official_links(self) -> None:
        excluded_url = "https://www.jonloomer.com/one-click-capi-activated/"
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
            "meta-business-news-discovered": META_BUSINESS_NEWS,
        }
        discovered_fetches = 0

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            nonlocal discovered_fetches
            if source["id"] == "meta-business-news-discovered":
                discovered_fetches += 1
            return self.fetcher(bodies=bodies)(source, timeout)

        pipeline: dict[str, Any] = {}
        feed, next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            fetch,
            manual_exclusions=frozenset({excluded_url}),
            source_pipeline_stats=pipeline,
        )
        self.assertEqual(discovered_fetches, 0)
        self.assertEqual(pipeline["sources"]["meta-business-news-discovered"]["discoveredLinks"], 0)
        self.assertEqual(next_state["sources"]["meta-business-news-discovered"]["items"], {})
        self.assertNotIn(excluded_url, {item["url"] for item in feed["items"]})

    def test_other_article_can_still_discover_link_from_excluded_article(self) -> None:
        excluded_url = "https://www.jonloomer.com/one-click-capi-activated/"
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY_WITH_OFFICIAL_LINK,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
            "meta-business-news-discovered": META_BUSINESS_NEWS,
        }
        discovered_fetches = 0

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            nonlocal discovered_fetches
            if source["id"] == "meta-business-news-discovered":
                discovered_fetches += 1
            return self.fetcher(bodies=bodies)(source, timeout)

        pipeline: dict[str, Any] = {}
        feed, _next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            fetch,
            manual_exclusions=frozenset({excluded_url}),
            source_pipeline_stats=pipeline,
        )
        promoted = [item for item in feed["items"] if item["sourceId"] == "meta-business-news-discovered"]
        self.assertEqual(discovered_fetches, 1)
        self.assertEqual(pipeline["sources"]["meta-business-news-discovered"]["discoveredLinks"], 1)
        self.assertEqual(len(promoted), 1)
        self.assertEqual(promoted[0]["matchEvidence"], ["discovered-via:social-media-today-meta-ads"])

    def test_meta_business_news_date_accepts_observed_label_variants(self) -> None:
        cases = {
            "Announcement · April 15, 2026": "2026-04-15",
            "Announcements · June 23, 2026": "2026-06-23",
            "[Announcement] · [July 7, 2026]": "2026-07-07",
            "Best Practices · October 21, 2026": "2026-10-21",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(_meta_business_news_date(value), expected)
        self.assertEqual(_meta_business_news_date("no visible date", {"article:published_time": "2026-10-21T08:00:00+08:00"}), "2026-10-21")
        for text, metadata in [("Event October 21, 2026", {}), ("Best Practices · October 21, 2026", {"article:published_time": "2026-10-22"}), ("", {"article:published_time": "2026-02-30"})]:
            with self.subTest(text=text, metadata=metadata), self.assertRaises(ContractError):
                _meta_business_news_date(text, metadata)

    def test_meta_business_news_fb4b_header_date_is_bound_to_article_heading(self) -> None:
        source = self.config["discoveredSources"][0]
        url = "https://www.facebook.com/business/news/pixel-conversionsapi-updates"
        head = META_BUSINESS_NEWS.split("</head>")[0] + "</head>"
        title = "Removing Technical Barriers to Help Businesses Get More From Their Ads"
        def page(header: str, heading: str = title) -> str:
            return (head + '<body><h6>Announcements · January 1, 1999</h6>'
                    '<div role="main" id="FB4BResponsiveMainContent">' + header
                    + '<div><h1>' + heading + '</h1></div>'
                    + '<h6>Announcements · December 1, 2025</h6></div></body></html>')
        header = '<div><h6><span>Announcements</span> · <span>October 28, 2026</span></h6></div>'
        item = personal_feed._meta_business_news_item(source, url, page(header), ["social-media-today-meta-ads"])
        self.assertEqual(item["publishedDate"], "2026-10-28")
        for body in (page(""), page(header, "Different article title"), page(header).replace('role="main"', 'role="navigation"')):
            with self.subTest(body=body):
                self.assertIsNone(personal_feed._meta_business_news_item(source, url, body, ["social-media-today-meta-ads"])["publishedDate"])

    def test_business_help_promotes_only_verified_numeric_document(self) -> None:
        source = next(s for s in self.config["discoveredSources"] if s["id"] == "meta-business-help-discovered")
        url = "https://www.facebook.com/business/help/1822387965412520"
        body = (f'<html><head><title>View Creative Performance | Meta Business Help Center</title>'
                f'<link rel="canonical" href="{url}"><meta property="og:url" content="{url}">'
                '<meta property="og:type" content="website"><meta property="og:description" content="Review ad creative performance.">'
                '</head><body></body></html>')
        item = personal_feed._meta_business_help_item(source, url, body, ["social-media-today-meta-ads"])
        self.assertEqual(item["title"], "View Creative Performance")
        self.assertIsNone(item["publishedDate"])
        self.assertEqual(personal_feed._canonical_official_news_url(url + "?_sp=tracking", source), url)
        self.assertIsNone(personal_feed._canonical_official_news_url("https://www.facebook.com/business/help/not-news", source))
        self.assertIsNone(personal_feed._canonical_official_news_url("https://www.facebook.com.evil.example/business/help/123", source))
        for invalid in (body.replace('rel="canonical"', 'rel="alternate"'), body.replace('content="website"', 'content="article"'), body.replace('View Creative Performance |', 'Log in |')):
            with self.subTest(invalid=invalid), self.assertRaises(ContractError):
                personal_feed._meta_business_help_item(source, url, invalid, ["social-media-today-meta-ads"])

    def test_undated_help_discovery_preserves_observation_and_runs_jev(self) -> None:
        url = "https://www.facebook.com/business/help/1822387965412520"
        help_html = (f'<html><head><title>View Creative Performance | Meta Business Help Center</title>'
                     f'<link rel="canonical" href="{url}"><meta property="og:url" content="{url}">'
                     '<meta property="og:type" content="website"><meta property="og:description" content="Review ad creative performance.">'
                     '</head><body></body></html>')
        rss = SOCIAL_MEDIA_TODAY_WITH_OFFICIAL_LINK.replace(
            "https://www.facebook.com/business/news/pixel-conversionsapi-updates?utm_source=social", url
        )
        seen = []
        def classify(source: dict, raw: dict) -> tuple[str, list[str]]:
            if source["id"] == "meta-business-help-discovered":
                seen.append(raw["url"])
            return "included", ["jev:strategic_signal"]
        fetch = self.fetcher(bodies={"social-media-today-meta-ads": rss, "meta-business-help-discovered": help_html})
        empty = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        feed, state = collect(self.config, empty, 1, NOW, fetch, jev_classifier=classify)
        item = next(item for item in feed["items"] if item["url"] == url)
        self.assertEqual(item["sourceId"], "meta-business-help-discovered")
        self.assertIsNone(item["publishedDate"])
        self.assertEqual(seen, [url])
        feed2, _ = collect(self.config, state, 1, NOW + timedelta(days=1), fetch, jev_classifier=classify)
        self.assertEqual(next(item for item in feed2["items"] if item["url"] == url)["firstObservedAt"], item["firstObservedAt"])

    def test_discovered_meta_page_is_verified_and_promoted_as_official(self) -> None:
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
            "meta-business-news-discovered": META_BUSINESS_NEWS,
        }
        pipeline: dict = {}
        feed, next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=pipeline,
        )
        descriptor = next(source for source in feed["sources"] if source["id"] == "meta-business-news-discovered")
        promoted = next(item for item in feed["items"] if item["sourceId"] == "meta-business-news-discovered")
        self.assertEqual(descriptor["classification"], "official")
        self.assertEqual(promoted["url"], "https://www.facebook.com/business/news/pixel-conversionsapi-updates")
        self.assertEqual(promoted["title"], "Removing Technical Barriers to Help Businesses Get More From Their Ads")
        self.assertEqual(promoted["publishedDate"], "2026-04-15")
        self.assertIsNone(promoted["updatedDate"])
        self.assertEqual(promoted["matchEvidence"], ["discovered-via:jon-loomer-meta-ads"])
        self.assertNotIn("sourceContext", json.dumps(feed))
        self.assertNotIn("sourceContext", json.dumps(next_state))
        discovered_pipeline = pipeline["sources"]["meta-business-news-discovered"]
        self.assertEqual(
            (
                discovered_pipeline["mode"],
                discovered_pipeline["fetched"],
                discovered_pipeline["discoveredLinks"],
                discovered_pipeline["attemptedLinks"],
                discovered_pipeline["rejectedLinks"],
                discovered_pipeline["retainedItems"],
            ),
            ("discovered_official", True, 1, 1, 0, 1),
        )
        validate_feed(feed, self.config)
        validate_state(next_state, self.config)

    def test_duplicate_discovered_official_url_is_fetched_once_with_all_origins_recorded(self) -> None:
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY_WITH_OFFICIAL_LINK,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
            "meta-business-news-discovered": META_BUSINESS_NEWS,
        }
        fetch_count = 0

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            nonlocal fetch_count
            if source["id"] == "meta-business-news-discovered":
                fetch_count += 1
            return self.fetcher(bodies=bodies)(source, timeout)

        pipeline: dict[str, Any] = {}
        feed, next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            fetch,
            source_pipeline_stats=pipeline,
        )
        promoted = [item for item in feed["items"] if item["sourceId"] == "meta-business-news-discovered"]
        self.assertEqual(len(promoted), 1)
        self.assertEqual(fetch_count, 1)
        self.assertEqual(
            promoted[0]["matchEvidence"],
            ["discovered-via:jon-loomer-meta-ads", "discovered-via:social-media-today-meta-ads"],
        )
        retained = next(iter(next_state["sources"]["meta-business-news-discovered"]["items"].values()))
        self.assertEqual(retained["matchEvidence"], promoted[0]["matchEvidence"])
        counts = pipeline["sources"]["meta-business-news-discovered"]
        self.assertEqual((counts["discoveredLinks"], counts["attemptedLinks"], counts["rejectedLinks"], counts["retainedItems"]), (1, 1, 0, 1))
        validate_feed(feed, self.config)
        validate_state(next_state, self.config)

    def test_discovered_page_failure_isolated_without_leaking_details(self) -> None:
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY_WITH_OFFICIAL_LINK,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
        }

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["id"] == "meta-business-news-discovered":
                raise URLError("secret response from blocked URL")
            return self.fetcher(bodies=bodies)(source, timeout)

        pipeline: dict = {}
        feed, next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            fetch,
            source_pipeline_stats=pipeline,
        )
        self.assertEqual(len(feed["items"]), 4)
        self.assertNotIn("meta-business-news-discovered", {source["id"] for source in feed["sources"]})
        self.assertEqual(next_state["sources"]["meta-business-news-discovered"]["items"], {})
        counts = pipeline["sources"]["meta-business-news-discovered"]
        self.assertEqual((counts["fetched"], counts["attemptedLinks"], counts["rejectedLinks"]), (False, 1, 1))
        output = io.StringIO()
        with redirect_stdout(output):
            _print_source_pipeline_stats(pipeline)
        self.assertNotIn("secret response", output.getvalue())
        self.assertNotIn("pixel-conversionsapi-updates", output.getvalue())

    def test_discovered_page_with_mismatched_canonical_url_is_not_promoted(self) -> None:
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
            "meta-business-news-discovered": META_BUSINESS_NEWS.replace(
                'content="https://www.facebook.com/business/news/pixel-conversionsapi-updates"',
                'content="https://www.facebook.com/business/news/a-different-article"',
            ),
        }
        pipeline: dict = {}
        feed, _state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
            source_pipeline_stats=pipeline,
        )
        self.assertNotIn("meta-business-news-discovered", {item["sourceId"] for item in feed["items"]})
        counts = pipeline["sources"]["meta-business-news-discovered"]
        self.assertEqual(
            (counts["fetched"], counts["parsedItems"], counts["validItems"], counts["rejectedLinks"]),
            (True, 1, 0, 1),
        )

    def test_transient_discovered_page_failure_keeps_prior_verified_item(self) -> None:
        bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY,
            "jon-loomer-meta-ads": JON_WITH_OFFICIAL_LINK,
            "meta-business-news-discovered": META_BUSINESS_NEWS,
        }
        _feed, seeded = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(bodies=bodies),
        )

        def fetch(source: dict, timeout: float) -> tuple[str, str]:
            if source["id"] == "meta-business-news-discovered":
                raise URLError("temporary block")
            return self.fetcher(bodies=bodies)(source, timeout)

        pipeline: dict[str, Any] = {}
        feed, next_state = collect(
            self.config,
            seeded,
            1,
            NOW.replace(day=30),
            fetch,
            source_pipeline_stats=pipeline,
        )
        promoted = next(item for item in feed["items"] if item["sourceId"] == "meta-business-news-discovered")
        self.assertEqual(promoted["lastObservedAt"], "2026-08-29T09:00:00Z")
        retained = next(iter(next_state["sources"]["meta-business-news-discovered"]["items"].values()))
        self.assertEqual(retained["lastObservedAt"], "2026-08-29T09:00:00Z")
        discovered = pipeline["sources"]["meta-business-news-discovered"]
        self.assertEqual((discovered["matchedItems"], discovered["carriedForwardItems"], discovered["retainedItems"]), (0, 1, 1))

    def test_first_collection_publishes_provenance_labelled_baseline_without_human_decisions(self) -> None:
        state = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        feed, next_state = collect(self.config, state, 1, NOW, self.fetcher())
        self.assertEqual(len(feed["sources"]), 5)
        self.assertEqual(len(feed["items"]), 4)
        self.assertEqual(feed["schemaVersion"], FEED_V5_SCHEMA_VERSION)
        self.assertEqual({item["sourceId"] for item in feed["items"]}, {"meta-product-news-rss", "meta-business-sdk-releases", "social-media-today-meta-ads", "jon-loomer-meta-ads"})
        sdk = next(item for item in feed["items"] if item["sourceId"] == "meta-business-sdk-releases")
        self.assertEqual(sdk["updatedDate"], "2026-08-29")
        self.assertTrue(all(item["firstObservedAt"] == "2026-08-29T09:00:00Z" for item in feed["items"]))
        self.assertTrue(all(item["presentation"]["locales"]["en"]["status"] == "missing" for item in feed["items"]))
        self.assertTrue(all(item["presentation"]["sourceFingerprint"] for item in feed["items"]))
        self.assertTrue(all(source["relevanceRevision"] for source in next_state["sources"].values()))
        self.assertEqual(
            set(next_state["sources"]),
            {source["id"] for source in self.config["sources"] + self.config["discoveredSources"]},
        )
        self.assertNotIn("sourceContext", json.dumps(next_state))
        validate_feed(feed, self.config)
        validate_state(next_state, self.config)

    def test_generated_presentation_is_cached_by_content_fingerprint(self) -> None:
        calls: list[tuple[str, str]] = []

        def presenter(title: str, source_context: str, _policy: dict) -> dict[str, str]:
            calls.append((title, source_context))
            return {"shortHeadlineEn": f"{title} headline", "summaryEn": f"{title} summary", "shortHeadlineJa": f"{title} の短見出し", "summaryJa": f"{title} の要約"}

        initial_state = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        feed, seeded = collect(self.config, initial_state, 1, NOW, self.fetcher(), presenter)
        self.assertEqual(len(calls), 4)
        self.assertTrue(all(item["presentation"]["locales"]["en"]["status"] == "machine" for item in feed["items"]))
        self.assertTrue(all(item["presentation"]["locales"]["ja"]["status"] == "machine" for item in feed["items"]))
        self.assertNotIn("sourceContext", json.dumps(seeded))

        calls.clear()
        unchanged_feed, unchanged_state = collect(self.config, seeded, 1, NOW.replace(day=30), self.fetcher(), presenter)
        self.assertEqual(calls, [])
        self.assertEqual(
            next(item for item in unchanged_feed["items"] if item["sourceId"] == "social-media-today-meta-ads")["presentation"]["locales"]["en"]["generatedAt"],
            "2026-08-29T09:00:00Z",
        )

        calls.clear()
        changed_bodies = {
            "meta-product-news-rss": META,
            "meta-business-sdk-releases": SDK,
            "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY.replace("campaign controls", "measurement controls"),
            "jon-loomer-meta-ads": JON,
        }
        changed_feed, changed_state = collect(self.config, unchanged_state, 1, NOW.replace(day=31), self.fetcher(bodies=changed_bodies), presenter)
        self.assertEqual(len(calls), 1)
        changed = next(item for item in changed_feed["items"] if item["sourceId"] == "social-media-today-meta-ads")
        self.assertEqual(changed["presentation"]["locales"]["en"]["generatedAt"], "2026-08-31T09:00:00Z")
        validate_state(changed_state, self.config)

    def test_presentation_backfill_is_bounded_and_reports_safe_source_counts(self) -> None:
        calls: list[tuple[str, str]] = []
        stats: dict = {}

        def presenter(title: str, source_context: str, _policy: dict) -> dict[str, str]:
            calls.append((title, source_context))
            return {"shortHeadlineEn": f"{title} headline", "summaryEn": f"{title} summary", "shortHeadlineJa": f"{title} の短見出し", "summaryJa": f"{title} の要約"}

        feed, next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            presenter,
            presentation_limit=1,
            presentation_stats=stats,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(stats["requestLimit"], 1)
        self.assertTrue(stats["rendererEnabled"])
        self.assertEqual((stats["eligible"], stats["attempted"], stats["generated"], stats["failed"], stats["deferred"]), (4, 1, 1, 0, 3))
        self.assertEqual(sum(source["eligible"] for source in stats["sources"].values()), 4)
        self.assertEqual(sum(source["attempted"] for source in stats["sources"].values()), 1)
        self.assertNotIn("campaign controls", json.dumps(stats))
        self.assertNotIn("Meta expands Ads Manager", json.dumps(stats))
        self.assertEqual(sum(item["presentation"]["locales"]["en"]["status"] == "machine" for item in feed["items"]), 1)
        validate_state(next_state, self.config)

    def test_published_japanese_backfill_uses_saved_text_and_only_public_items(self) -> None:
        original_feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(),
        )
        excluded = frozenset({original_feed["items"][-1]["url"]})
        selected = original_feed["items"][:2]
        source_id = selected[0]["sourceId"]
        english_record = next(
            record for record in state["sources"][source_id]["items"].values()
            if record["url"] == selected[0]["url"]
        )
        english_record["presentation"] = _merge_locale_presentation(
            english_record["presentation"], english_record["fingerprint"], "en",
            {"shortHeadlineEn": "English headline", "summaryEn": "Verified English summary"},
            "2026-08-29T09:00:00Z",
        )
        title_item = selected[1]
        title_key, title_record = next(
            (key, record) for key, record in state["sources"][title_item["sourceId"]]["items"].items()
            if record["url"] == title_item["url"]
        )
        queue = {}
        for _ in range(5):
            personal_feed._record_retry_failure(
                queue, title_item["sourceId"], title_key, title_record["fingerprint"],
                "ja", "response_invalid_shape", "2026-08-29T09:00:00Z",
            )
        state["presentationRetryQueue"] = personal_feed._retry_queue_payload(queue)
        feed = build_feed(state, self.config, original_feed["generatedAt"], excluded)
        calls: list[tuple[str, str | None]] = []

        def translate(title: str, english_summary: str | None, _policy: dict) -> dict[str, str]:
            calls.append((title, english_summary))
            if english_summary:
                return {"shortHeadlineJa": "日本語見出し", "summaryJa": "日本語の要約"}
            return {"shortHeadlineJa": "タイトルの日本語訳"}

        updated_feed, updated_state, stats = backfill_published_japanese(
            self.config, state, feed, excluded, NOW.replace(day=30), 2, translate,
        )
        self.assertEqual(stats, {"eligible": 3, "attempted": 2, "completed": 1, "headlineOnly": 1, "failed": 0})
        self.assertEqual(calls[0], ("English headline", "Verified English summary"))
        self.assertNotIn((title_item["title"], None), calls)
        self.assertEqual([item["id"] for item in updated_feed["items"]], [item["id"] for item in feed["items"]])
        self.assertEqual(updated_feed["generatedAt"], feed["generatedAt"])
        self.assertEqual(updated_feed["items"][0]["presentation"]["locales"]["ja"]["status"], "machine")
        title_fields = updated_feed["items"][1]["presentation"]["locales"]["ja"]["fields"]
        self.assertEqual(title_fields["shortHeadline"]["status"], "missing")
        self.assertEqual(title_fields["summary"]["status"], "missing")
        self.assertTrue(any(entry["itemKey"] == title_key and entry["locale"] == "ja" and entry["quarantined"] for entry in updated_state["presentationRetryQueue"]["entries"]))
        self.assertNotIn(original_feed["items"][-1]["url"], {item["url"] for item in updated_feed["items"]})
        validate_state(updated_state, self.config)
        validate_feed(updated_feed, self.config)

    def test_published_japanese_backfill_rejects_stale_feed_without_requests(self) -> None:
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(),
        )
        stale = copy.deepcopy(feed)
        stale["items"][0]["title"] = "Stale public title"
        with self.assertRaisesRegex(ContractError, "public feed and state differ"):
            backfill_published_japanese(
                self.config, state, stale, frozenset(), NOW, 1,
                lambda *_args: self.fail("stale feed must not call Groq"),
            )

    def test_published_japanese_backfill_failure_keeps_publication_and_saves_only_safe_code(self) -> None:
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(),
        )

        def fail(_title: str, _summary: str | None, _policy: dict) -> dict[str, str]:
            raise ValueError("secret response body")

        updated_feed, updated_state, stats = backfill_published_japanese(
            self.config, state, feed, frozenset(), NOW.replace(day=30), 1, fail,
        )
        self.assertEqual(updated_feed, feed)
        self.assertEqual(stats["failed"], 1)
        self.assertEqual(len(updated_state["presentationRetryQueue"]["entries"]), 1)
        self.assertEqual(updated_state["presentationRetryQueue"]["entries"][0]["lastFailureCode"], "response_invalid_shape")
        self.assertNotIn("secret response body", json.dumps(updated_state))

    def test_published_japanese_backfill_records_only_safe_openai_diagnostics(self) -> None:
        feed, state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1, NOW, self.fetcher(),
        )
        diagnostics: list[dict[str, Any]] = []

        def fail(_title: str, _summary: str | None, _policy: dict) -> dict[str, str]:
            raise PresentationError(
                "rate_limited_429", attempts=2,
                provider_error_type="rate_limit_error", provider_error_code="slow_down",
                rate_limit_headers={"retry_after": "5", "remaining_tokens": "0", "secret": "SECRET"},
            )

        updated_feed, updated_state, stats = backfill_published_japanese(
            self.config, state, feed, frozenset(), NOW.replace(day=30), 1, fail,
            failure_diagnostics=diagnostics,
        )
        self.assertEqual(updated_feed, feed)
        self.assertEqual(stats["failed"], 1)
        self.assertEqual(diagnostics[0]["attempts"], 2)
        self.assertEqual(diagnostics[0]["providerErrorCode"], "slow_down")
        self.assertEqual(diagnostics[0]["retryAfter"], "5")
        self.assertNotIn("SECRET", json.dumps(diagnostics))
        queued = updated_state["presentationRetryQueue"]["entries"][0]
        self.assertEqual(queued["lastFailureCode"], "rate_limited_429")
        self.assertEqual(queued["lastProviderErrorCode"], "slow_down")
        self.assertEqual(queued["failureCount"], 1)
        self.assertEqual(queued["locale"], "ja")

    def test_presentation_stats_record_safe_attempt_count_and_limit_headers(self) -> None:
        stats = _presentation_stats(self.config, True, 1, self.config["policies"]["bilingualPresentation"])
        source_id = self.config["sources"][0]["id"]
        error = PresentationError(
            "rate_limited_429", attempts=2,
            provider_error_type="rate_limit_error", provider_error_code="slow_down",
            rate_limit_headers={"retry_after": "2", "remaining_tokens": "0", "secret": "SECRET"},
        )
        personal_feed._record_presentation_failure(stats, source_id, error.code, error)
        self.assertEqual(stats["failureAttemptCounts"], {"rate_limited_429:2": 1})
        self.assertEqual(stats["rateLimitDiagnostics"][0]["attempts"], 2)
        self.assertNotIn("SECRET", json.dumps(stats))

    def test_source_pipeline_reports_safe_match_counts_without_source_content(self) -> None:
        pipeline: dict = {}
        collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            source_pipeline_stats=pipeline,
        )
        social = pipeline["sources"]["social-media-today-meta-ads"]
        self.assertEqual(pipeline["parserVersion"], "meta-ads-personal-feed-parser/v4")
        self.assertTrue(all(pipeline["sources"][source["id"]]["fetched"] for source in self.config["sources"]))
        self.assertFalse(pipeline["sources"]["meta-business-news-discovered"]["fetched"])
        self.assertEqual(
            (social["parsedItems"], social["validItems"], social["matchedItems"], social["excludedItems"]),
            (2, 2, 1, 1),
        )
        self.assertEqual(social["matchGroupMatches"], [2, 1])
        self.assertEqual(social["retainedItems"], 1)
        sdk = pipeline["sources"]["meta-business-sdk-releases"]
        self.assertEqual(
            (sdk["parsedItems"], sdk["validItems"], sdk["matchedItems"], sdk["freshnessExcludedItems"], sdk["retainedItems"]),
            (1, 1, 1, 0, 1),
        )
        self.assertTrue(all(pipeline["sources"][source["id"]]["responseBytes"] > 0 for source in self.config["sources"]))
        self.assertEqual(pipeline["sources"]["meta-business-news-discovered"]["responseBytes"], 0)
        output = io.StringIO()
        with redirect_stdout(output):
            _print_source_pipeline_stats(pipeline)
        log = output.getvalue()
        self.assertIn("SOURCE_PIPELINE: id=social-media-today-meta-ads", log)
        self.assertIn("carried_forward=0 retained=1", log)
        self.assertIn("SOURCE_MATCH_GROUP: id=social-media-today-meta-ads group=1 matched=2", log)
        self.assertIn("SOURCE_MATCH_GROUP: id=social-media-today-meta-ads group=2 matched=1", log)
        self.assertNotIn("campaign controls", log)
        self.assertNotIn("Meta expands Ads Manager", log)

    def test_presentation_backfill_rejects_out_of_policy_limit_before_fetching(self) -> None:
        def unexpected_fetch(_source: dict, _timeout: float) -> tuple[str, str]:
            raise AssertionError("invalid backfill limit must not fetch a source")

        with self.assertRaisesRegex(ContractError, "from 1 to 50"):
            collect(
                self.config,
                {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
                1,
                NOW,
                unexpected_fetch,
                presentation_limit=51,
            )

    def test_presentation_failure_remains_pending_without_blocking_publication(self) -> None:
        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("source content is intentionally not exposed")

        state = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        stats: dict = {}
        feed, next_state = collect(self.config, state, 1, NOW, self.fetcher(), failing_presenter, presentation_stats=stats)
        self.assertEqual(len(feed["items"]), 4)
        self.assertTrue(all(item["presentation"]["locales"]["en"]["status"] == "missing" for item in feed["items"]))
        self.assertNotIn("intentionally not exposed", json.dumps(next_state))
        self.assertEqual((stats["attempted"], stats["generated"], stats["failed"]), (4, 0, 4))
        self.assertEqual(stats["failureReasons"], {"unknown": 4})
        self.assertNotIn("intentionally not exposed", json.dumps(stats))
        validate_feed(feed, self.config)

    def test_failed_presentation_isolated_queue_defers_and_retries_by_locale(self) -> None:
        calls: list[str] = []

        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            calls.append("bilingual")
            raise PresentationError("http_400")

        initial = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        _feed, failed_state = collect(self.config, initial, 1, NOW, self.fetcher(), failing_presenter)
        queue = failed_state["presentationRetryQueue"]["entries"]
        self.assertEqual(len(queue), 8)
        self.assertTrue(all(entry["failureCount"] == 1 for entry in queue))
        self.assertTrue(all(entry["nextRetryAt"] == "2026-08-29T10:00:00Z" for entry in queue))
        self.assertTrue(all(entry["locale"] in {"en", "ja"} for entry in queue))

        calls.clear()
        stats: dict[str, Any] = {}
        _feed, deferred_state = collect(
            self.config,
            failed_state,
            1,
            NOW + timedelta(minutes=30),
            self.fetcher(),
            failing_presenter,
            presentation_stats=stats,
        )
        self.assertEqual(calls, [])
        self.assertEqual(stats["attempted"], 0)
        self.assertEqual(stats["retryDeferred"], 4)
        self.assertEqual(len(deferred_state["presentationRetryQueue"]["entries"]), 8)

        calls.clear()
        _feed, retried_state = collect(
            self.config,
            deferred_state,
            1,
            NOW + timedelta(hours=1),
            self.fetcher(),
            failing_presenter,
        )
        self.assertEqual(len(calls), 4)
        retried_queue = retried_state["presentationRetryQueue"]["entries"]
        self.assertTrue(all(entry["failureCount"] == 2 for entry in retried_queue))
        self.assertTrue(all(entry["nextRetryAt"] == "2026-08-29T12:00:00Z" for entry in retried_queue))
        validate_state(retried_state, self.config)

    def test_retry_queue_quarantines_after_max_failures_and_manual_retry_releases_it(self) -> None:
        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400")

        state: dict[str, Any] = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        _feed, state = collect(
            self.config,
            state,
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            presentation_limit=1,
        )
        for _attempt in range(4):
            first_entry = state["presentationRetryQueue"]["entries"][0]
            retry_at = datetime.fromisoformat(first_entry["nextRetryAt"].replace("Z", "+00:00"))
            _feed, state = collect(
                self.config,
                state,
                1,
                retry_at,
                self.fetcher(),
                failing_presenter,
                presentation_limit=1,
            )
        queue = state["presentationRetryQueue"]["entries"]
        self.assertEqual(len(queue), 2)
        self.assertTrue(all(entry["failureCount"] == 5 for entry in queue))
        self.assertTrue(all(entry["quarantined"] and entry["nextRetryAt"] is None for entry in queue))

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            if locale == "en":
                return {"shortHeadlineEn": "Recovered headline", "summaryEn": "Recovered summary"}
            return {"shortHeadlineJa": "復旧見出し", "summaryJa": "復旧要約"}

        feed, recovered_state = collect(
            self.config,
            state,
            1,
            NOW + timedelta(days=30),
            self.fetcher(),
            locale_item=locale_presenter,
            presentation_limit=1,
            retry_failed=True,
        )
        self.assertEqual(recovered_state["presentationRetryQueue"]["entries"], [])
        recovered = feed["items"][0]["presentation"]["locales"]
        self.assertEqual(recovered["en"]["status"], "machine")
        self.assertEqual(recovered["ja"]["status"], "machine")
        validate_state(recovered_state, self.config)
        validate_feed(feed, self.config)

    def test_retry_json_validate_failed_releases_only_exactly_classified_quarantine(self) -> None:
        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400", provider_error_code="json_validate_failed")

        state: dict[str, Any] = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        _feed, state = collect(
            self.config,
            state,
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            presentation_limit=1,
        )
        for _attempt in range(4):
            entry = state["presentationRetryQueue"]["entries"][0]
            retry_at = datetime.fromisoformat(entry["nextRetryAt"].replace("Z", "+00:00"))
            _feed, state = collect(
                self.config,
                state,
                1,
                retry_at,
                self.fetcher(),
                failing_presenter,
                presentation_limit=1,
            )

        queue = state["presentationRetryQueue"]["entries"]
        self.assertTrue(all(entry["lastProviderErrorCode"] == "json_validate_failed" for entry in queue))
        retained_entry = next(entry for entry in queue if entry["locale"] == "ja")
        retained_entry["lastProviderErrorCode"] = "other_provider_error"

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            if locale == "en":
                return {"shortHeadlineEn": "Recovered headline", "summaryEn": "Recovered summary"}
            return {"shortHeadlineJa": "復旧見出し", "summaryJa": "復旧要約"}

        stats: dict[str, Any] = {}
        feed, recovered_state = collect(
            self.config,
            state,
            1,
            NOW + timedelta(days=30),
            self.fetcher(),
            locale_item=locale_presenter,
            presentation_limit=1,
            presentation_stats=stats,
            retry_json_validate_failed=True,
        )
        self.assertEqual(stats["retryReleasedJsonValidateFailed"], 1)
        self.assertEqual(feed["items"][0]["presentation"]["locales"]["en"]["status"], "machine")
        retained_queue = recovered_state["presentationRetryQueue"]["entries"]
        self.assertEqual(len(retained_queue), 1)
        self.assertEqual(retained_queue[0]["lastProviderErrorCode"], "other_provider_error")
        validate_state(recovered_state, self.config)
        validate_feed(feed, self.config)

    def test_targeted_retry_options_require_an_explicit_safe_combination(self) -> None:
        state: dict[str, Any] = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        with self.assertRaisesRegex(ContractError, "retry-legacy-http-400 requires retry-json-validate-failed"):
            collect(
                self.config,
                state,
                1,
                NOW,
                self.fetcher(),
                retry_legacy_http_400=True,
            )
        with self.assertRaisesRegex(ContractError, "retry-failed cannot be combined with targeted retry options"):
            collect(
                self.config,
                state,
                1,
                NOW,
                self.fetcher(),
                retry_failed=True,
                retry_json_validate_failed=True,
            )

    def test_retry_json_validate_failed_does_not_infer_a_provider_code_for_legacy_queue_entries(self) -> None:
        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("http_400", provider_error_code="json_validate_failed")

        state: dict[str, Any] = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        _feed, state = collect(
            self.config,
            state,
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            presentation_limit=1,
        )
        for _attempt in range(4):
            entry = state["presentationRetryQueue"]["entries"][0]
            retry_at = datetime.fromisoformat(entry["nextRetryAt"].replace("Z", "+00:00"))
            _feed, state = collect(
                self.config,
                state,
                1,
                retry_at,
                self.fetcher(),
                failing_presenter,
                presentation_limit=1,
            )

        legacy = copy.deepcopy(state)
        legacy_queue = legacy["presentationRetryQueue"]
        legacy_queue["schemaVersion"] = "meta-ads-personal-feed-presentation-retry/v1"
        for entry in legacy_queue["entries"]:
            del entry["lastProviderErrorCode"]

        stats: dict[str, Any] = {}
        _feed, migrated = collect(
            self.config,
            legacy,
            1,
            NOW + timedelta(days=30),
            self.fetcher(),
            presentation_limit=1,
            presentation_stats=stats,
            retry_json_validate_failed=True,
        )
        self.assertEqual(stats["retryReleasedJsonValidateFailed"], 0)
        self.assertTrue(
            all(entry["lastProviderErrorCode"] == "legacy_unknown" for entry in migrated["presentationRetryQueue"]["entries"])
        )

        def locale_presenter(_title: str, _context: str, _policy: dict, locale: str) -> dict[str, str]:
            if locale == "en":
                return {"shortHeadlineEn": "Recovered headline", "summaryEn": "Recovered summary"}
            return {"shortHeadlineJa": "復旧見出し", "summaryJa": "復旧要約"}

        recovery_stats: dict[str, Any] = {}
        feed, recovered = collect(
            self.config,
            migrated,
            1,
            NOW + timedelta(days=31),
            self.fetcher(),
            locale_item=locale_presenter,
            presentation_limit=1,
            presentation_stats=recovery_stats,
            retry_json_validate_failed=True,
            retry_legacy_http_400=True,
        )
        self.assertEqual(recovery_stats["retryReleasedLegacyHttp400"], 2)
        self.assertEqual(recovered["presentationRetryQueue"]["entries"], [])
        # The one-request limit recovers only the released candidate. Other
        # candidates remain pending and must not be mistaken for a failed
        # targeted retry.
        self.assertEqual(feed["items"][0]["presentation"]["locales"]["en"]["status"], "machine")
        validate_state(recovered, self.config)
        validate_feed(feed, self.config)

    def test_presentation_failure_logs_only_reason_codes(self) -> None:
        stats: dict = {}

        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError("response_invalid_json")

        collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            presentation_stats=stats,
        )
        self.assertEqual(stats["failureReasons"], {"response_invalid_json": 4})
        self.assertEqual(
            sum(source["failureReasons"].get("response_invalid_json", 0) for source in stats["sources"].values()),
            4,
        )
        output = io.StringIO()
        with redirect_stdout(output):
            _print_presentation_stats(stats)
        self.assertIn("PRESENTATION_FAILURE: code=response_invalid_json count=4", output.getvalue())
        self.assertNotIn("campaign controls", output.getvalue())

    def test_presentation_failure_logs_only_provider_type_and_code(self) -> None:
        stats: dict = {}

        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError(
                "http_400",
                provider_error_type="invalid_request_error",
                provider_error_code="blocked_api_access",
            )

        feed, _next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            presentation_stats=stats,
        )
        self.assertEqual(len(feed["items"]), 4)
        output = io.StringIO()
        with redirect_stdout(output):
            _print_presentation_stats(stats)
        log = output.getvalue()
        self.assertIn("PRESENTATION_ERROR_TYPE: error_type=invalid_request_error count=4", log)
        self.assertIn("PRESENTATION_ERROR_CODE: error_code=blocked_api_access count=4", log)
        self.assertNotIn("blocked_api_access", json.dumps(feed))
        self.assertNotIn("blocked_api_access", json.dumps(stats["failureReasons"]))

    def test_rate_limit_failure_logs_only_allowlisted_header_diagnostics(self) -> None:
        stats: dict = {}
        secret_body_marker = "private provider response body"

        def failing_presenter(_title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            raise PresentationError(
                "rate_limited_429",
                attempts=3,
                provider_error_type="tokens",
                provider_error_code="rate_limit_exceeded",
                rate_limit_headers={
                    "retry_after": "12",
                    "remaining_tokens": "0",
                    "reset_tokens": "8.25s",
                    "unexpected": secret_body_marker,
                },
            )

        feed, next_state = collect(
            self.config,
            {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}},
            1,
            NOW,
            self.fetcher(),
            failing_presenter,
            presentation_stats=stats,
        )
        output = io.StringIO()
        with redirect_stdout(output):
            _print_presentation_stats(stats)
        log = output.getvalue()
        self.assertIn(
            "PRESENTATION_RATE_LIMIT: source_id=meta-product-news-rss attempts=3 "
            "retry_after=12 remaining_tokens=0 reset_tokens=8.25s",
            log,
        )
        self.assertNotIn(secret_body_marker, log)
        self.assertNotIn(secret_body_marker, json.dumps(feed))
        self.assertNotIn(secret_body_marker, json.dumps(next_state))
        self.assertNotIn("unexpected", json.dumps(next_state))

    def test_presentation_contract_rejects_stale_fingerprint_and_overlong_text(self) -> None:
        def presenter(title: str, _source_context: str, _policy: dict) -> dict[str, str]:
            return {"shortHeadlineEn": f"{title} headline", "summaryEn": f"{title} summary", "shortHeadlineJa": f"{title} の短見出し", "summaryJa": f"{title} の要約"}

        state = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        feed, next_state = collect(self.config, state, 1, NOW, self.fetcher(), presenter)
        source_id = "meta-product-news-rss"
        key, record = next(iter(next_state["sources"][source_id]["items"].items()))
        stale = copy.deepcopy(next_state)
        stale["sources"][source_id]["items"][key]["presentation"]["sourceFingerprint"] = "0" * 64
        with self.assertRaisesRegex(ContractError, "sourceFingerprint"):
            validate_state(stale, self.config)

        overlong = copy.deepcopy(feed)
        overlong["items"][0]["presentation"]["locales"]["ja"]["summary"] = "あ" * 1601
        with self.assertRaisesRegex(ContractError, "JSON Schema"):
            validate_feed(overlong, self.config)

    def test_legacy_state_is_upgraded_without_persisting_source_context(self) -> None:
        legacy_state = {"schemaVersion": "meta-ads-personal-feed-state/v1", "updatedAt": None, "sources": {}}
        feed, upgraded = collect(self.config, legacy_state, 1, NOW.replace(day=30), self.fetcher())
        self.assertEqual(upgraded["schemaVersion"], STATE_V5_SCHEMA_VERSION)
        self.assertEqual(feed["schemaVersion"], FEED_V5_SCHEMA_VERSION)
        self.assertTrue(all(item["presentation"]["locales"]["en"]["status"] == "missing" for item in feed["items"]))
        self.assertNotIn("sourceContext", json.dumps(upgraded))
        validate_state(upgraded, self.config)

    def test_v3_fixed_fixture_executes_json_schema_and_python_validation(self) -> None:
        fixture = json.loads(V3_FIXTURE.read_text(encoding="utf-8"))
        legacy_config = copy.deepcopy(self.config)
        legacy_config["sources"] = [source for source in legacy_config["sources"] if source["id"] != "adsuploader-blog"]
        validated = validate_feed(fixture, legacy_config)
        self.assertEqual(validated["schemaVersion"], FEED_V3_SCHEMA_VERSION)
        self.assertEqual(validated["defaultLocale"], "en")
        self.assertEqual(validated["availableLocales"], ["en", "ja"])
        self.assertEqual(validated["items"][0]["presentation"]["locales"]["ja"]["status"], "machine")
        self.assertEqual(validated["items"][1]["presentation"]["locales"]["en"]["status"], "missing")

        schema_invalid = copy.deepcopy(fixture)
        del schema_invalid["items"][0]["presentation"]["locales"]["en"]["summary"]
        with self.assertRaisesRegex(ContractError, "JSON Schema"):
            validate_feed(schema_invalid, legacy_config)

        immutable_input_invalid = copy.deepcopy(fixture)
        immutable_input_invalid["items"][0]["presentation"]["locales"]["ja"]["inputHash"] = "0" * 64
        with self.assertRaisesRegex(ContractError, "immutable input"):
            validate_feed(immutable_input_invalid, legacy_config)

    def test_v4_fixed_fixture_requires_a_public_lane_and_lane_evidence(self) -> None:
        fixture = json.loads(V4_FIXTURE.read_text(encoding="utf-8"))
        legacy_config = copy.deepcopy(self.config)
        legacy_config["sources"] = [source for source in legacy_config["sources"] if source["id"] != "adsuploader-blog"]
        validated = validate_feed(fixture, legacy_config)
        self.assertEqual(validated["schemaVersion"], FEED_V4_SCHEMA_VERSION)
        self.assertEqual([item["lane"] for item in validated["items"]], ["action", "watch"])

        invalid = copy.deepcopy(fixture)
        invalid["items"][0]["lane"] = "drop"
        with self.assertRaisesRegex(ContractError, "JSON Schema"):
            validate_feed(invalid, legacy_config)

        invalid = copy.deepcopy(fixture)
        invalid["items"][0]["laneEvidence"] = []
        with self.assertRaisesRegex(ContractError, "JSON Schema"):
            validate_feed(invalid, legacy_config)

    def test_v5_feed_excludes_internal_publication_classification(self) -> None:
        fixture = json.loads(V4_FIXTURE.read_text(encoding="utf-8"))
        fixture["schemaVersion"] = FEED_V5_SCHEMA_VERSION
        for item in fixture["items"]:
            item.pop("lane")
            item.pop("laneEvidence")
        legacy_config = copy.deepcopy(self.config)
        legacy_config["sources"] = [source for source in legacy_config["sources"] if source["id"] != "adsuploader-blog"]
        validated = validate_feed(fixture, legacy_config)
        self.assertEqual(validated["schemaVersion"], FEED_V5_SCHEMA_VERSION)
        self.assertTrue(all("lane" not in item and "laneEvidence" not in item for item in validated["items"]))


    def test_nonempty_v3_migration_preserves_records_and_removes_drop_retry_queue(self) -> None:
        source_id = "jon-loomer-meta-ads"
        item_key = "https://www.jonloomer.com/chatgpt-ads-automated-bidding/"
        fingerprint = "a" * 64
        presentation = _missing_bilingual_presentation(fingerprint, "bilingual-v1")
        v3_state = {
            "schemaVersion": STATE_V3_SCHEMA_VERSION,
            "updatedAt": "2026-08-29T09:00:00Z",
            "sources": {
                source_id: {
                    "relevanceRevision": "jon-loomer-v3",
                    "items": {
                        item_key: {
                            "url": item_key,
                            "title": "ChatGPT Ads Get Automated Bidding, Placements, and URL Parameters",
                            "publishedDate": "2026-08-29",
                            "updatedDate": None,
                            "matchEvidence": ["category:Meta Advertising", "term:meta ads"],
                            "fingerprint": fingerprint,
                            "firstObservedAt": "2026-08-29T09:00:00Z",
                            "lastObservedAt": "2026-08-29T09:00:00Z",
                            "presentation": presentation,
                        }
                    },
                }
            },
            "presentationRetryQueue": {
                "schemaVersion": "meta-ads-personal-feed-presentation-retry/v2",
                "entries": [{
                    "sourceId": source_id,
                    "itemKey": item_key,
                    "fingerprint": fingerprint,
                    "locale": "en",
                    "failureCount": 1,
                    "lastFailureAt": "2026-08-29T09:00:00Z",
                    "nextRetryAt": "2026-08-29T10:00:00Z",
                    "lastFailureCode": "http_400",
                    "lastProviderErrorCode": "json_validate_failed",
                    "quarantined": False,
                }],
            },
        }
        validate_state(v3_state, self.config)
        migrated = migrate_state_v3_to_v4(v3_state, self.config)
        migrated_record = migrated["sources"][source_id]["items"][item_key]
        self.assertEqual(migrated_record["lane"], "drop")
        self.assertEqual(migrated_record["firstObservedAt"], "2026-08-29T09:00:00Z")
        self.assertEqual(migrated_record["presentation"], presentation)
        self.assertEqual(migrated["presentationRetryQueue"]["entries"], [])

        v5_state = migrate_state_v4_to_v5(migrated, self.config)
        self.assertEqual(v5_state["sources"][source_id]["items"][item_key]["publicationStatus"], "drop")

        feed, next_state = collect(self.config, v3_state, 1, NOW, self.fetcher())
        retained = next_state["sources"][source_id]["items"][item_key]
        self.assertEqual(next_state["schemaVersion"], STATE_V5_SCHEMA_VERSION)
        self.assertEqual(retained["publicationStatus"], "drop")
        self.assertEqual(retained["firstObservedAt"], "2026-08-29T09:00:00Z")
        self.assertEqual(retained["presentation"], presentation)
        self.assertNotIn(item_key, {item["url"] for item in feed["items"]})
        self.assertFalse(any(
            entry["sourceId"] == source_id and entry["itemKey"] == item_key
            for entry in next_state["presentationRetryQueue"]["entries"]
        ))

    def test_v2_state_and_feed_migrate_one_way_to_v3_with_missing_locales(self) -> None:
        # Production files are intentionally updated by scheduled collection.
        # Keep this migration test on a fixed v2 input instead of making its
        # meaning depend on the latest production schema version.
        source = self.config["sources"][1]
        fingerprint = "a" * 64
        presentation = {
            "schemaVersion": "meta-ads-personal-feed-presentation/v1",
            "status": "pending",
            "shortHeadlineJa": None,
            "summaryJa": None,
            "sourceFingerprint": fingerprint,
            "generatedAt": None,
        }
        record = {
            "url": "https://github.com/facebook/facebook-nodejs-business-sdk/releases/tag/v27.0.0",
            "title": "v27.0.0",
            "publishedDate": "2026-08-29",
            "updatedDate": None,
            "matchEvidence": ["all"],
            "fingerprint": fingerprint,
            "firstObservedAt": "2026-08-29T09:00:00Z",
            "lastObservedAt": "2026-08-29T09:00:00Z",
            "presentation": presentation,
        }
        v2_state = {
            "schemaVersion": STATE_SCHEMA_VERSION,
            "updatedAt": "2026-08-29T09:00:00Z",
            "sources": {source["id"]: {"items": {"v27.0.0": record}}},
        }
        v2_feed = {
            "schemaVersion": FEED_SCHEMA_VERSION,
            "generatedAt": "2026-08-29T09:00:00Z",
            "sources": [
                {key: configured[key] for key in ("id", "name", "classification", "sourceUrl", "platforms")}
                for configured in self.config["sources"]
            ],
            "items": [
                {
                    "id": "meta-business-sdk-releases-aaaaaaaaaaaaaaaaaaaa",
                    "sourceId": source["id"],
                    "title": record["title"],
                    "url": record["url"],
                    "publishedDate": record["publishedDate"],
                    "updatedDate": record["updatedDate"],
                    "firstObservedAt": record["firstObservedAt"],
                    "lastObservedAt": record["lastObservedAt"],
                    "platforms": source["platforms"],
                    "matchEvidence": record["matchEvidence"],
                    "presentation": presentation,
                }
            ],
        }
        migrated_state = migrate_state_v2_to_v3(v2_state, self.config)
        migrated_feed = migrate_feed_v2_to_v3(v2_feed, self.config)

        self.assertEqual(migrated_state["schemaVersion"], STATE_V3_SCHEMA_VERSION)
        self.assertEqual(migrated_feed["schemaVersion"], FEED_V3_SCHEMA_VERSION)
        self.assertEqual(migrated_feed["defaultLocale"], "en")
        self.assertEqual(migrated_feed["availableLocales"], ["en", "ja"])
        self.assertEqual(len(migrated_feed["items"]), len(v2_feed["items"]))
        self.assertTrue(all(item["presentation"]["locales"]["en"]["status"] == "missing" for item in migrated_feed["items"]))
        self.assertTrue(all(item["presentation"]["locales"]["ja"]["status"] == "missing" for item in migrated_feed["items"]))
        self.assertNotIn("短見出し", json.dumps(migrated_state, ensure_ascii=False))
        self.assertNotIn("sourceContext", json.dumps(migrated_state))
        self.assertTrue(all(source["relevanceRevision"] == "legacy-v2" for source in migrated_state["sources"].values()))
        validate_state(migrated_state, self.config)
        validate_feed(migrated_feed, self.config)

        with self.assertRaisesRegex(ContractError, "accepts only"):
            migrate_state_v2_to_v3(migrated_state, self.config)
        with self.assertRaisesRegex(ContractError, "accepts only"):
            migrate_feed_v2_to_v3(migrated_feed, self.config)

    def test_changed_rss_item_updates_in_place_and_keeps_initial_observation(self) -> None:
        initial_state = {"schemaVersion": STATE_SCHEMA_VERSION, "updatedAt": None, "sources": {}}
        _feed, seeded = collect(self.config, initial_state, 1, NOW, self.fetcher())
        changed_bodies = {"meta-product-news-rss": META, "meta-business-sdk-releases": SDK, "social-media-today-meta-ads": SOCIAL_MEDIA_TODAY.replace("campaign controls", "measurement controls"), "jon-loomer-meta-ads": JON}
        feed, state = collect(self.config, seeded, 1, NOW.replace(day=30), self.fetcher(bodies=changed_bodies))
        social_media_today = next(item for item in feed["items"] if item["sourceId"] == "social-media-today-meta-ads")
        self.assertEqual(social_media_today["title"], "Meta expands Ads Manager measurement controls")
        self.assertEqual(social_media_today["firstObservedAt"], "2026-08-29T09:00:00Z")
        self.assertEqual(social_media_today["lastObservedAt"], "2026-08-30T09:00:00Z")
        self.assertEqual(len(state["sources"]["social-media-today-meta-ads"]["items"]), 1)

    def test_fetch_failure_preserves_existing_state_and_public_feed_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_path = root / "state.json"
            output_path = root / "feed.json"
            state_bytes = b'{"schemaVersion":"meta-ads-personal-feed-state/v1","updatedAt":null,"sources":{}}\n'
            output_bytes = b'{"schemaVersion":"meta-ads-personal-feed/v1","generatedAt":null,"sources":[],"items":[]}\n'
            state_path.write_bytes(state_bytes)
            output_path.write_bytes(output_bytes)
            with self.assertRaises(URLError):
                collect_and_write(DEFAULT_CONFIG, state_path, output_path, 1, now=NOW, fetch_body=self.fetcher(fail=True))
            self.assertEqual(state_path.read_bytes(), state_bytes)
            self.assertEqual(output_path.read_bytes(), output_bytes)

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "true", "TYPESAFE_API_KEY": "fixture-key"}, clear=False)
    def test_failed_main_writes_safe_jev_routing_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "jev-routing.json"
            with patch.object(personal_feed, "collect_and_write", side_effect=ContractError("secret response body")), patch(
                "sys.argv", ["collector", "--jev-routing-report", str(report_path)]
            ):
                self.assertEqual(main(), 1)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["runStatus"], "failed")
            self.assertEqual(report["failureCode"], "collector_failure")
            rendered = json.dumps(report)
            self.assertNotIn("secret response body", rendered)
            self.assertNotIn("fixture-key", rendered)


if __name__ == "__main__":
    unittest.main()
