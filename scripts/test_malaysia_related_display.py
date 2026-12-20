import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import build_malaysia_news_index as builder
import malaysia_news_disaster_display as display
import malaysia_related_display as related
from test_malaysia_news_disaster_display import markdown, response


class RelatedDisplayTest(unittest.TestCase):
    def test_group_preserves_article_and_source_and_takes_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-11-16.md"
            path.write_text(markdown(), encoding="utf-8")
            articles = builder.ordered_items(builder.parse_markdown(path))
            keys = [display.article_key(builder.display_full_headline(item), builder.item_summary_body(item), item.source_url) for item in articles]
            classifications = display.bind_labels(response(), [
                dict(id=i, headline=builder.display_full_headline(item), summary=builder.item_summary_body(item), url=item.source_url)
                for i, item in enumerate(articles, 1)])
            report = {"markdown_sha256": display.document_hash(markdown()), "status": "applied",
                      "schema_version": 1, "labels": classifications,
                      "related": {"status": "applied", "groups": [[keys[0], keys[1]]]}}
            path.with_suffix(".display.json").write_text(json.dumps(report), encoding="utf-8")
            day = builder.parse_markdown(path)
            day.items[-1].category = builder.CATEGORIES[1]
            day.display_labels[keys[2]]["kind"] = "none"
            day.display_labels[keys[-2]]["kind"] = "political_statement"
            html = builder.render_daily_page(day)
            self.assertNotIn('class="daily-item-head"', html)
            self.assertNotIn('class="item-number"', html)
            self.assertNotIn('class="item-category"', html)
            self.assertIn(':is(.daily-category-head, .disaster-heading, .statement-heading, #related-heading) { border-bottom: 1px solid var(--line);', html)
            self.assertIn('id="category-1">暮らし</h2>', html)
            self.assertIn('id="category-2">社会・経済</h2>', html)
            self.assertIn('class="related-group"', html)
            self.assertIn('id="related-heading">同じ出来事の報道</h2>', html)
            for markup, attribute in ((builder.render_daily_sections(day), "id"),
                                      (builder.render_category_navigation(day), "href")):
                prefix = "#" if attribute == "href" else ""
                positions = [markup.index(f'{attribute}="{prefix}{section}"') for section in
                             ("disaster-heading", "category-1", "category-2", "related-heading", "statement-heading")]
                self.assertEqual(positions, sorted(positions))
            self.assertEqual(html.count('class="daily-item"'), len(articles))
            for i in range(1, len(articles) + 1):
                self.assertEqual(html.count(f'id="article-{i}"'), 1)
                self.assertEqual(html.count(f'href="https://example.test/{i}"'), 1)
            self.assertNotIn('href="#article-1" class="missing"', html)
            report["markdown_sha256"] = "stale"
            path.with_suffix(".display.json").write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(builder.parse_markdown(path).related_groups, [])

    def test_classifier_failure_and_invalid_groups_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-11-16.md"
            path.write_text(markdown(), encoding="utf-8")
            for value in ({"groups": [[1, 1]]}, {"groups": [[1, 999]]}, {"groups": [[1, 2], [2, 3]]}):
                mock = Mock(return_value=SimpleNamespace(parsed=value))
                self.assertEqual(related.classify(path, "key", "gpt-6-luna", request=mock)["status"], "failed")
                mock.assert_called_once()
            mock = Mock(side_effect=TimeoutError())
            self.assertEqual(related.classify(path, "key", "gpt-6-luna", request=mock)["groups"], [])
