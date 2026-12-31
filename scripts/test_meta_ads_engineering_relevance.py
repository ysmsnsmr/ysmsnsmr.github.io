from dataclasses import replace
import json
import os
import unittest
from unittest.mock import patch

from meta_ads_engineering_article import validate_engineering_article
from meta_ads_engineering_relevance import (
    EngineeringRelevance,
    classify_engineering_relevance,
    engineering_jev_from_environment,
)
from meta_ads_personal_feed import ContractError
from jev_shadow_transport import JevRequestError
from test_meta_ads_engineering_article import HTML, URL


def response(choice):
    return {"model": "jev-1.13.0", "answers": {"adsRelevance": {
        "type": "choice", "choice": choice, "confidence": 0.9,
        "probabilities": {
            key: 0.9 if key == choice else 0.1 / 3
            for key in ("direct_impact", "strategic_signal", "unrelated", "unclear")
        },
    }}}


class EngineeringRelevanceTests(unittest.TestCase):
    def setUp(self):
        self.article = validate_engineering_article(URL, URL, HTML)

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "true", "TYPESAFE_API_KEY": "test-only"})
    @patch("meta_ads_personal_feed.post_jev_request")
    def test_reuses_existing_request_and_only_sends_title_and_description(self, post):
        post.return_value = response("strategic_signal")
        stats = {}
        classify = engineering_jev_from_environment(1, stats)
        self.assertEqual(classify(self.article), EngineeringRelevance("candidate", "jev:strategic_signal"))
        payload, _, timeout = post.call_args.args
        self.assertEqual(timeout, 1)
        self.assertEqual(payload["state"], {"title": self.article.title, "sourceContext": self.article.description})
        self.assertIn("adsRelevance", payload["questions"])
        self.assertEqual(stats["results"][0]["sourceId"], "meta-engineering-discovered")
        self.assertNotIn(self.article.title, json.dumps(stats))
        self.assertNotIn(self.article.url, json.dumps(stats))

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "true", "TYPESAFE_API_KEY": "test-only"})
    @patch("meta_ads_personal_feed.post_jev_request")
    def test_audio_codec_does_not_reach_provider(self, post):
        article = replace(self.article, title="MLow: Low bitrate audio codec", description="Voice call audio compression.")
        self.assertEqual(engineering_jev_from_environment(1)(article).reason, "no-explicit-ads-signal")
        post.assert_not_called()

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "true", "TYPESAFE_API_KEY": "test-only"})
    @patch("meta_ads_personal_feed.post_jev_request")
    def test_existing_choices_are_not_automatically_published(self, post):
        classify = engineering_jev_from_environment(1)
        for choice, decision in [
            ("direct_impact", "candidate"), ("strategic_signal", "candidate"),
            ("unrelated", "excluded"), ("unclear", "hold"),
        ]:
            with self.subTest(choice=choice):
                post.return_value = response(choice)
                self.assertEqual(classify(self.article), EngineeringRelevance(decision, "jev:" + choice))

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "false"})
    @patch("meta_ads_personal_feed.post_jev_request")
    def test_disabled_jev_holds_even_a_clear_ads_article(self, post):
        self.assertEqual(engineering_jev_from_environment(1)(self.article).decision, "hold")
        post.assert_not_called()

    @patch.dict(os.environ, {"META_ADS_JEV_ROUTING_ENABLED": "true", "TYPESAFE_API_KEY": "test-only"})
    @patch("meta_ads_personal_feed.post_jev_request")
    def test_provider_failure_propagates_without_candidate(self, post):
        post.side_effect = JevRequestError("timeout")
        with self.assertRaisesRegex(ContractError, "timeout"):
            engineering_jev_from_environment(1)(self.article)

    def test_gem_ads_recommendation_is_eligible(self):
        article = replace(self.article, title="GEM: Ads Recommendation", description="Model architecture.")
        self.assertEqual(classify_engineering_relevance(article, None).reason, "jev-disabled")
