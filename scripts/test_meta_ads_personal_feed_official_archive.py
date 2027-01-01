import json
import unittest
from datetime import date

from build_meta_ads_official_archive import OUTPUT, build_archive
from meta_ads_personal_feed import (
    DEFAULT_MANUAL_EXCLUSIONS, PUBLICATION_INCLUDED, _canonical_url, load_config, load_manual_exclusions,
)


class OfficialArchiveTest(unittest.TestCase):
    def test_committed_archive_does_not_publish_manual_exclusions(self):
        archive = json.loads(OUTPUT.read_text(encoding="utf-8"))
        excluded = load_manual_exclusions(DEFAULT_MANUAL_EXCLUSIONS, load_config())
        urls = [_canonical_url(item["url"]) for item in [*archive["dated"], *archive["undatedHelp"]]]
        self.assertFalse(excluded.intersection(urls), "regenerate the archive after editing manual exclusions")
        self.assertEqual(len(set(urls)), len(urls))
        self.assertFalse(any("github.com/facebook/facebook-nodejs-business-sdk/releases" in url for url in urls))

    def test_cutoff_verified_update_and_undated_help(self):
        def record(slug, published=None, updated=None, status=PUBLICATION_INCLUDED):
            return {
                "title": slug, "url": f"https://example.org/{slug}",
                "publishedDate": published, "updatedDate": updated,
                "firstObservedAt": "2027-01-01T00:00:00Z", "publicationStatus": status,
            }

        blog = "official-blog"
        help_id = "meta-business-help-discovered"
        config = {
            "sources": [{"id": blog, "name": "Blog", "classification": "official"},
                        {"id": "private-blog", "name": "Private", "classification": "official", "publishEnabled": False},
                        {"id": "third-party", "name": "Other", "classification": "unofficial"}],
            "discoveredSources": [{"id": help_id, "name": "Help", "classification": "official"}],
        }
        records = {
            blog: [record("boundary", "2026-01-01"), record("old", "2025-12-31"),
                   record("updated", "2025-12-31", "2026-11-02"),
                   record("future", "2027-01-02"), record("no-date"),
                   record("excluded", "2026-11-07"), record("not-included", "2026-11-07", status="drop")],
            help_id: [record("undated-help"), record("old-help", "2025-12-31")],
            "third-party": [record("unofficial", "2026-11-07")],
            "private-blog": [record("hidden", "2026-11-07")],
        }
        state = {"sources": {key: {"items": {r["title"]: r for r in items}} for key, items in records.items()}}
        excluded = frozenset({_canonical_url("https://example.org/excluded")})
        archive = build_archive(state, config, excluded, date(2027, 1, 1))
        self.assertEqual([(r["en"], r["date"], r["kind"]) for r in archive["dated"]],
                         [("updated", "2026-11-02", "updated"), ("boundary", "2026-01-01", "published")])
        self.assertEqual([r["en"] for r in archive["undatedHelp"]], ["undated-help"])
        self.assertNotIn("date", archive["undatedHelp"][0])
