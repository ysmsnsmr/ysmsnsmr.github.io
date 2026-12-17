import unittest

from malaysia_topic_preview import build_preview


class TopicPreviewTests(unittest.TestCase):
    articles = [{"id": i, "url": f"https://example.test/{i}"} for i in range(1, 4)]
    topics = [{"claim": "BAP RM200", "sources": [1, 2, 3]},
              {"claim": "Toll discount agreed in principle", "sources": [3]}]

    def test_topics_and_links_survive_without_unverified_dates(self):
        result = build_preview(self.articles, self.topics)
        self.assertEqual(len(result["topics"]), 2)
        self.assertEqual(result["topics"][0]["urls"], result["original_urls"])
        self.assertEqual(result["topics"][1]["urls"], result["original_urls"][2:])
        self.assertNotIn("verified_dates", result["topics"][0])

    def test_verified_dates_are_added_separately(self):
        evidence = {"url": "https://www.moe.gov.my/example", "dates": {"A": "2027-01-10"}}
        result = build_preview(self.articles, self.topics, {1: evidence})
        self.assertEqual(result["topics"][0]["verified_dates"], evidence)
        self.assertNotIn("verified_dates", result["topics"][1])

    def test_rejects_date_and_unrepresented_or_unknown_source(self):
        for row in ({"claim": "開始は1月4日", "sources": [1, 2, 3]},
                    {"claim": "BAP", "sources": [1, 2]},
                    {"claim": "BAP", "sources": [1, 2, 4]}):
            with self.subTest(row=row), self.assertRaises(ValueError):
                build_preview(self.articles, [row])
