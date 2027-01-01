import json
import unittest
from datetime import date

from meta_ads_personal_feed import (
    DEFAULT_MANUAL_EXCLUSIONS, DEFAULT_STATE, _canonical_url, load_config, load_manual_exclusions,
    official_archive_date, build_feed, validate_feed, ContractError,
)


class OfficialYearTest(unittest.TestCase):
    def test_verified_dates(self):
        for published, updated, expected in [
            ("2026-01-01", None, "published"), ("2025-12-31", None, None),
            ("2025-12-31", "2026-03-01", "updated"), (None, None, None),
            ("2027-01-02", None, None),
        ]:
            result = official_archive_date(dict(publishedDate=published, updatedDate=updated), date(2027, 1, 1))
            self.assertEqual(result and result[1], expected)

    def test_overflow_is_only_verified_official(self):
        config = load_config()
        state = json.loads(DEFAULT_STATE.read_text())
        excluded = load_manual_exclusions(DEFAULT_MANUAL_EXCLUSIONS, config)
        config["policies"]["maxPublishedItems"] = 1
        feed = build_feed(state, config, state["updatedAt"], excluded)
        validate_feed(feed, config)
        official = {s["id"] for s in feed["sources"] if s["classification"] == "official"}
        for item in feed["items"][1:]:
            self.assertIn(item["sourceId"], official)
            self.assertTrue(item["publishedDate"] or item["updatedDate"])
            self.assertNotIn(_canonical_url(item["url"]), excluded)
            self.assertNotIn("github.com/", item["url"])
        feed["items"][-1].update(publishedDate=None, updatedDate=None)
        with self.assertRaises(ContractError):
            validate_feed(feed, config)
