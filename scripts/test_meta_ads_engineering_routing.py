from datetime import date, timedelta
import unittest
from unittest.mock import Mock

from meta_ads_engineering_article import EngineeringArticle, validate_engineering_article
from meta_ads_engineering_relevance import EngineeringRelevance, classify_engineering_relevance
from meta_ads_engineering_routing import route_engineering_citations
from test_meta_ads_engineering_article import HTML, URL

TODAY = date(2026, 12, 31)


def article_at(age: int, slug="test-ads", title="Ads Ranking"):
    published = TODAY - timedelta(days=age)
    url = f"https://engineering.fb.com/{published:%Y/%m/%d}/ml-applications/{slug}/"
    return EngineeringArticle(url, title, "Technical overview", published)


class EngineeringRoutingTests(unittest.TestCase):
    def setUp(self):
        self.classify = Mock(return_value=EngineeringRelevance("candidate", "jev:strategic_signal"))

    def route(self, articles, urls=None):
        return route_engineering_citations(
            [article.url for article in articles] if urls is None else urls,
            {article.url: article for article in articles},
            self.classify,
            as_of=TODAY,
        )

    def test_365_is_inclusive_and_366_is_reference_only(self):
        recent, edge, old = (article_at(age) for age in (364, 365, 366))
        result = self.route([recent, edge, old])
        self.assertEqual(result.news_candidates, (recent, edge))
        self.assertEqual(result.official_references, (recent.url, edge.url, old.url))

    def test_reused_validation_and_jev_adapter_keep_old_article_as_reference(self):
        article = validate_engineering_article(URL, URL, HTML, as_of=TODAY)
        classifier = Mock(return_value=("included", ["jev:strategic_signal"]))
        result = route_engineering_citations(
            [URL], {URL: article},
            lambda item: classify_engineering_relevance(item, classifier),
            as_of=article.published_date + timedelta(days=366),
        )
        classifier.assert_called_once()
        self.assertEqual(result.news_candidates, ())
        self.assertEqual(result.official_references, (URL,))

    def test_held_or_unrelated_articles_do_not_appear_in_either_output(self):
        old, recent = article_at(500), article_at(10)
        for decision in ("hold", "excluded"):
            with self.subTest(decision=decision):
                self.classify.return_value = EngineeringRelevance(decision, "test")
                result = self.route([old, recent])
                self.assertEqual(result.news_candidates, ())
                self.assertEqual(result.official_references, ())

    def test_origin_membership_and_deduplication(self):
        cited, other_origin = article_at(800), article_at(801)
        result = self.route(
            [cited, other_origin],
            [cited.url + "?utm_source=test#foo", cited.url.rstrip("/"), cited.url],
        )
        self.assertEqual(result.news_candidates, ())
        self.assertEqual(result.official_references, (cited.url,))
        self.classify.assert_called_once_with(cited)
        self.assertEqual(self.route([cited], []).official_references, ())

    def test_invalid_missing_future_and_mismatched_articles_do_not_reach_jev(self):
        future, missing = article_at(-1), article_at(30)
        result = route_engineering_citations(
            [future.url, missing.url, URL, URL.replace("fb.com", "fb.com.example")],
            {future.url: future, URL: missing},
            self.classify,
            as_of=TODAY,
        )
        self.assertEqual(result.official_references, ())
        self.assertEqual(result.news_candidates, ())
        self.classify.assert_not_called()
