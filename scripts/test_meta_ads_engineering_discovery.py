import json
from pathlib import Path
import unittest

from meta_ads_engineering_discovery import discover_engineering_citations
from meta_ads_personal_feed import (
    ContractError,
    _article_official_references,
    _validate_official_references,
    load_config,
    validate_feed,
)
from test_meta_ads_engineering_article import URL


def link(slug="example-ads-article", suffix=""):
    return f'<a href="{URL.replace("example-ads-article", slug)}{suffix}">Reference</a>'


class EngineeringDiscoveryTests(unittest.TestCase):
    def test_paragraph_quote_and_sources_only_in_primary_article(self):
        markup = f"""
        <nav><p>{link("nav")}</p></nav>
        <article>
            <p>{link(suffix="?utm_source=article")}</p>
            <blockquote>{link("quote")}</blockquote>
            <details class="post-sources"><ul><li>{link("citation")}</li><li>{link()}</li></ul></details>
            <p><a href="{URL.replace("fb.com", "fb.com.example")}">Fake</a></p>
            <div class="related-news"><p>{link("related")}</p></div>
            <aside><p>{link("aside")}</p></aside>
            <footer><p>{link("footer")}</p></footer>
            <section aria-hidden="true"><p>{link("hidden")}</p></section>
            <div>{link("unscoped")}</div>
        </article>
        <article><p>{link("second-article")}</p></article>
        """
        self.assertEqual(discover_engineering_citations("https://samuellamour.com/post", markup), (
            URL, URL.replace("example-ads-article", "quote"), URL.replace("example-ads-article", "citation"),
        ))

    def test_vendor_body_templates_are_scoped_to_matching_hosts(self):
        cases = [
            ("https://www.krick.com/post", f'<div class="news-single"><div class="article-type-blog"><div class="newscontent"><div class="ce-text"><p>{link()}</p></div></div></div></div>'),
            ("https://gigazine.net/post", f'<div id="article"><div class="cntimage"><b>{link()}</b></div><div class="related"><p>{link("related")}</p></div></div>'),
        ]
        for origin, markup in cases:
            with self.subTest(origin=origin):
                self.assertEqual(discover_engineering_citations(origin, markup), (URL,))
                self.assertEqual(discover_engineering_citations("https://example.org/post", markup), ())

    def test_contract_accepts_only_canonical_urls_and_old_collector_stays_unchanged(self):
        self.assertEqual(_validate_official_references([URL], "test"), [URL])
        self.assertEqual(_article_official_references(f"<article><p>{link()}</p></article>"), [])
        for invalid in (
            URL.rstrip("/"), URL + "?utm_source=x", URL + "#id", URL.replace("10/28", "02/30"),
            URL.replace("fb.com", "fb.com.example"), URL.replace("fb.com/", "fb.com:443/"),
        ):
            with self.subTest(url=invalid), self.assertRaises(ContractError):
                _validate_official_references([invalid], "test")

    def test_v5_feed_accepts_reference_on_unofficial_but_not_official_item(self):
        path = Path(__file__).resolve().parents[1] / "meta-ads-updates" / "personal-feed.json"
        fixture = json.loads(path.read_text(encoding="utf-8"))
        config = load_config()
        classes = {source["id"]: source["classification"] for source in fixture["sources"]}
        unofficial = next(item for item in fixture["items"] if classes[item["sourceId"]] == "unofficial")
        official = next(item for item in fixture["items"] if classes[item["sourceId"]] == "official")
        unofficial["officialReferences"] = [URL]
        validate_feed(fixture, config)
        official["officialReferences"] = [URL]
        with self.assertRaisesRegex(ContractError, "require an unofficial source"):
            validate_feed(fixture, config)
