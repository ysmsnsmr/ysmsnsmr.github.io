from datetime import date
import unittest

from meta_ads_engineering_article import (
    EngineeringArticleError,
    canonical_engineering_article_url,
    validate_engineering_article,
)

URL = "https://engineering.fb.com/2026/10/28/ml-applications/example-ads-article/"
HTML = f"""
<html><head>
<link rel="canonical" href="{URL}">
<meta property="og:url" content="{URL}">
<meta property="og:description" content="Ads retrieval &amp; ranking">
<meta property="article:published_time" content="2026-10-28T16:00:01Z">
</head><body>
<h1>Example <em>engineering</em> article</h1>
<time class="published updated" datetime="2026-10-28">OCTOBER 28, 2026</time>
<aside><time class="entry-date published" datetime="2025-01-02">Jan 2, 2025</time></aside>
</body></html>
"""


class EngineeringArticleTests(unittest.TestCase):
    def validate(self, markup=HTML, final_url=URL, as_of=date(2026, 12, 31)):
        return validate_engineering_article(URL + "?utm_source=publisher#intro", final_url, markup, as_of=as_of)

    def test_article_metadata(self):
        article = self.validate(final_url=URL.rstrip("/"))
        self.assertEqual(article.url, URL)
        self.assertEqual(article.title, "Example engineering article")
        self.assertEqual(article.description, "Ads retrieval & ranking")
        self.assertEqual(article.published_date, date(2026, 10, 28))

    def test_invalid_urls(self):
        for url in [
            URL.replace("https:", "http:"), URL.replace("fb.com", "fb.com.example"),
            URL.replace("//", "//user@"), URL.replace("fb.com", "fb.com:443"),
            URL.replace("10/28", "02/30"), URL.replace("example-", "%65xample-"),
            URL + "?redirect=elsewhere", "https://engineering.fb.com/category/ads/",
            URL.replace("example", "exam\nple"),
        ]:
            with self.subTest(url=url), self.assertRaises(EngineeringArticleError):
                canonical_engineering_article_url(url)

    def test_final_url_must_identify_same_article(self):
        with self.assertRaises(EngineeringArticleError):
            self.validate(final_url=URL.replace("example-ads", "other-ads"))

    def test_missing_or_conflicting_article_metadata(self):
        for markup in [
            HTML.replace('rel="canonical"', 'rel="alternate"'),
            HTML.replace('property="og:url"', 'property="x:url"'),
            HTML.replace(f'content="{URL}"', 'content="https://example.org/"'),
            HTML.replace('<h1>', '<h2>'),
            HTML.replace('property="og:description"', 'property="description"'),
            HTML.replace("</head>", '<link rel="canonical" href="https://example.org/"></head>'),
        ]:
            with self.subTest(markup=markup), self.assertRaises(EngineeringArticleError):
                self.validate(markup)

    def test_dates_have_independent_evidence(self):
        for markup in [
            HTML.replace("article:published_time", "article:modified_time"),
            HTML.replace("16:00:01Z", "16:00:01"),
            HTML.replace("2026-10-28T", "2026-10-29T"),
            HTML.replace('class="published updated"', 'class="updated"'),
            HTML.replace('datetime="2026-10-28"', 'datetime="2026-10-29"'),
            HTML.replace("OCTOBER 28", "OCTOBER 29"),
        ]:
            with self.subTest(markup=markup), self.assertRaises(EngineeringArticleError):
                self.validate(markup)

    def test_future_date_is_rejected_but_no_freshness_policy_is_applied(self):
        with self.assertRaises(EngineeringArticleError):
            self.validate(as_of=date(2026, 10, 27))
        self.assertEqual(self.validate(as_of=date(2030, 1, 1)).published_date, date(2026, 10, 28))
