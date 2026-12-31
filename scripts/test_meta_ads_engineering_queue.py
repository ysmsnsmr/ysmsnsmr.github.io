from datetime import date
import unittest
from unittest.mock import patch
from urllib.error import URLError

from meta_ads_engineering_queue import INDEX, ROOT, run_engineering_queue, validate_engineering_queue
from meta_ads_engineering_relevance import EngineeringRelevance
from test_meta_ads_engineering_article import HTML, URL

AS_OF = date(2026, 12, 31)
STAMP = "2026-12-31T00:00:00Z"
NAMESPACE = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
MAP = ROOT + "/post-sitemap.xml"
MAP2 = ROOT + "/post-sitemap2.xml"
OLD = ROOT + "/2025/01/01/ml-applications/old/"


class EngineeringQueueTests(unittest.TestCase):
    def setUp(self):
        self.clock = 0.0
        self.requests = []
        self.articles = [URL.replace("/ml-applications/", f"/category-{i}/") for i in range(8)]
        self.first = {url: "2026-10-29T00:00:00+00:00" for url in self.articles[:4]}
        self.second = {url: "2026-10-29T00:00:00+00:00" for url in self.articles[4:]}
        self.second[OLD] = "2026-12-30T00:00:00+00:00"
        self.extra_time = 0
        self.failures = set()

    def fetch(self, url, xml, timeout):
        self.requests.append((url, xml))
        self.assertGreater(timeout, 0)
        self.assertLessEqual(timeout, 5)
        if url in self.failures:
            raise URLError("test")
        if url == INDEX:
            links = (MAP, MAP2, ROOT + "/category-sitemap.xml", "https://evil.test/post-sitemap3.xml")
            return f'<sitemapindex {NAMESPACE}>' + "".join(f"<sitemap><loc>{v}</loc></sitemap>" for v in links) + "</sitemapindex>"
        if xml:
            rows = self.first if url == MAP else self.second if url == MAP2 else self.fail("not a post sitemap")
            return f'<urlset {NAMESPACE}>' + "".join(f"<url><loc>{v}</loc><lastmod>{s}</lastmod></url>" for v, s in rows.items()) + "</urlset>"
        self.clock += self.extra_time
        article = HTML.replace(URL, url)
        if url == OLD:
            return article.replace("2026-10-28", "2025-01-01").replace("OCTOBER 28, 2026", "JANUARY 1, 2025")
        return article

    def collect(self, entries=None, citations=None):
        self.requests.clear()
        return run_engineering_queue(
            entries or {}, citations or {}, self.fetch,
            lambda _: EngineeringRelevance("candidate", "jev:strategic_signal"),
            as_of=AS_OF, generated_at=STAMP, excluded=set(), clock=lambda: self.clock,
        )

    def assertFetched(self, articles):
        self.assertCountEqual([url for url, is_xml in self.requests if not is_xml], articles)

    def test_all_categories_without_five_item_limit_then_updated_only(self):
        entries, news, _, stats = self.collect()
        self.assertFetched(self.articles)
        self.assertEqual(len(news), 8)
        self.assertEqual(stats["deferredLinks"], 0)
        validate_engineering_queue({"entries": entries, "citations": {}}, set())
        self.assertEqual(self.collect(entries)[1], [])
        self.assertFetched([])
        url = self.articles[7]
        self.second[url] = "2026-12-20T00:00:00+00:00"
        self.assertEqual([article.url for article, _ in self.collect(entries)[1]], [url])
        self.assertFetched([url])

    def test_deadline_and_transient_failure_resume_even_if_sitemap_unavailable(self):
        self.extra_time = 21
        self.failures = {self.articles[0]}
        entries, news, _, stats = self.collect()
        self.assertEqual(len(news), 2)
        self.assertEqual(stats["deferredLinks"], 6)
        self.assertEqual(stats["rejectedLinks"], 1)
        self.extra_time = 0
        self.failures = {MAP2}
        _, resumed, _, stats = self.collect(entries)
        self.assertEqual(len(resumed), 6)
        self.assertEqual(stats["deferredLinks"], 0)
        self.assertTrue(stats["isolatedFailure"])
        self.assertEqual({a.url for a, _ in news + resumed}, set(self.articles))

    def test_old_article_requires_citation_even_if_recently_updated(self):
        entries, _, _, _ = self.collect()
        self.assertNotIn(OLD, entries)
        citations = {"rss-source": {"source-key": [OLD]}}
        entries, news, _, _ = self.collect(entries, citations)
        self.assertFetched([OLD])
        self.assertEqual(news, [])
        self.assertEqual(entries[OLD]["state"], "candidate")
        self.assertNotIn(OLD, self.collect(entries)[0])
