from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_malaysia_news_index as builder


SAMPLE_MARKDOWN = """【速報】

- 短見出し：雷雨・大雨に注意
- 結論：午後は雷雨に注意が必要です。
- 何が起きた：気象局が大雨警報を出しました。
- 何が起きた：対象地域では強風も予想されています。
- 生活への影響：移動時間に余裕が必要です。
- 次アクション：出発前に道路状況を確認。
- 出典：Example News
- 出典元URL：https://example.com/weather

【生活インパクト】

- 結論：公共交通の運行計画が更新されました。
- 補足：運行時間と乗り換え案内が更新されています。

【知っておくと得】

処理対象件数：12件
要約対象件数：2件
失敗したソース一覧：なし
"""


SHIFT_MARKDOWN = """【速報】

- 短見出し：速報記事
- 概要：速報の概要です。
- 出典：速報紙（2026年8月27日）
- 出典元URL：https://example.test/速報

【生活インパクト】

- 短見出し：生活記事
- 概要：生活への影響がある概要です。
- 出典：生活紙（2026年8月27日）
- 出典元URL：https://example.test/生活

【知っておくと得】

- 短見出し：記事詳細は出典へ
- 概要：この記事の詳細は出典リンクで確認できます。
- 出典：自動車紙（2026年8月27日）
- 出典元URL：https://example.test/fallback

- 短見出し：市場記事
- 概要：市場の概要です。
- 出典：市場紙（2026年8月27日）
- 出典元URL：https://example.test/market

処理対象件数：4件
要約対象件数：4件
失敗したソース一覧：なし
"""


V3_MARKDOWN = """【速報】

- 見出し：気象局、複数地域に雷雨と大雨を警戒
- 短見出し：複数地域で雷雨に警戒
- 概要：気象局は複数地域で雷雨と大雨が予想されるとして警戒を呼びかけました。
- 出典：Example News（2026年9月3日）
- 出典元URL：https://example.test/weather

【生活インパクト】

- 見出し：当局、MyKad印刷を一時中断へ
- 短見出し：MyKad印刷を一時中断
- 概要：カード移行作業のため、印刷サービスが一時的に中断されます。
- 出典：Example News（2026年9月3日）
- 出典元URL：https://example.test/mykad
"""


DISPLAY_CATEGORY_MARKDOWN = """【暮らしに関わる更新】

- 見出し：道路工事に伴う交差点閉鎖を延期
- 概要：交通調査のため予定されていた交差点閉鎖は延期されました。
- 出典：Example News（2026年9月22日）
- 出典元URL：https://example.test/road

【社会・経済の動き】

- 見出し：研究開発支援の方針を公表
- 概要：政府は研究開発を支える方針を公表しました。
- 出典：Example News（2026年9月22日）
- 出典元URL：https://example.test/research
"""


SOURCE_ONLY_MARKDOWN = V3_MARKDOWN + """
【原文のみ】

- 原題：Bursa Malaysia ends higher after BNM holds OPR
- 出典：Malay Mail（2026年9月4日）
- 出典元URL：https://example.test/bursa
"""


class MalaysiaNewsIndexTests(unittest.TestCase):
    def test_term_explanations_are_once_per_article_and_do_not_replace_places(self) -> None:
        item = builder.NewsItem(
            category="【暮らしに関わる更新】",
            headline="ジョホール州でRON95を調査",
            conclusion="RON95について調査。APIMSの値を確認。",
        )
        html = builder.render_daily_item(item, 2)
        self.assertEqual(html.count('popovertarget="term-2-ron95"'), 1)
        self.assertIn('popovertarget="term-2-apims"', html)
        self.assertIn('data-place-key="johor"', html)
        self.assertIn("オクタン価95のガソリン", html)

    def test_defined_terms_and_partial_words_do_not_get_explanations(self) -> None:
        item = builder.NewsItem(
            category="【暮らしに関わる更新】",
            headline="APIMSとRON950の情報",
            conclusion="大気汚染指数管理システム（APIMS）を確認。",
        )
        html = builder.render_daily_item(item, 3)
        self.assertNotIn('popovertarget="term-3-apims"', html)
        self.assertNotIn('popovertarget="term-3-ron95"', html)

    def parse_sample(self) -> builder.NewsDay:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "2026-08-20.md"
            path.write_text(SAMPLE_MARKDOWN, encoding="utf-8")
            return builder.parse_markdown(path)

    def test_update_time_is_read_from_daily_markdown_not_index_build_clock(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "2026-09-27.md"
            path.write_text("更新時点：2026-09-27T17:08:00+08:00\n\n" + DISPLAY_CATEGORY_MARKDOWN, encoding="utf-8")
            day = builder.parse_markdown(path)

        self.assertEqual(builder.format_update_time(day), "2026年9月27日 17:08 MYT")
        self.assertIn("17:08 MYT 時点のまとめ", builder.render_daily_page(day))
        self.assertEqual(builder.render_daily_page(day).count("17:08 MYT"), 1)
        self.assertNotIn("17:08 MYT", builder.render_html([day]))
        self.assertNotIn("時点の記録</p>", builder.render_daily_page(day))
        self.assertNotIn("時点の記録</p>", builder.render_html([day]))
        self.assertIn("現在の発表は出典で確認してください", builder.render_daily_page(day))
        home = builder.render_daily_page(day, is_home=True)
        self.assertIn('<h1>2026年9月27日 17:08 MYT 更新</h1>', home)
        self.assertEqual(home.count('17:08 MYT'), 1)
        self.assertIn('<p class="notice">警報・運行案内は掲載時点の情報です。', home)
        self.assertNotIn('<p class="eyebrow">Daily summary</p>', home)
        self.assertIn('href="./archive.html" aria-label="過去のニュース"', home)
        self.assertEqual(builder.format_update_time(self.parse_sample()), "更新時刻不明")
        self.assertIn('<h1>更新時刻は記録されていません</h1>', builder.render_daily_page(self.parse_sample(), is_home=True))

    def test_parser_keeps_repeated_detail_lines(self) -> None:
        day = self.parse_sample()

        self.assertEqual(day.items[0].what_happened, "気象局が大雨警報を出しました。 対象地域では強風も予想されています。")
        self.assertEqual(day.items[0].life_impact, "移動時間に余裕が必要です。")
        self.assertEqual(day.items[0].category, "【暮らしに関わる更新】")
        self.assertEqual(day.items[1].category, "【暮らしに関わる更新】")
        self.assertEqual(day.category_counts["【暮らしに関わる更新】"], 2)
        self.assertEqual(day.category_counts["【社会・経済の動き】"], 0)

    def test_pickup_headline_is_semantic_and_within_15_5_width(self) -> None:
        headline = "保健省は、霧による大気汚染が広がる中で、喘息と上気道感染の患者数が急増したと発表しました。健康大臣は注意を呼びかけています。"
        item = builder.NewsItem(category="【生活インパクト】", conclusion=headline)

        shortened = builder.shorten_pickup_headline(headline)
        card = builder.render_item_card(item)

        self.assertLessEqual(builder.headline_width(shortened), 15.5)
        self.assertEqual(shortened, "煙害で呼吸器疾患が急増")
        self.assertIn(f">{shortened}</h3>", card)
        self.assertNotIn("生活への影響", card)

    def test_archive_page_focuses_on_previous_news(self) -> None:
        page = builder.render_html([self.parse_sample()])

        self.assertIn("<h1>過去のニュースまとめ</h1>", page)
        self.assertIn('href="./index.html">← 今日のニュースまとめ</a>', page)
        self.assertNotIn("今日のまとめを読む", page)
        self.assertNotIn('href="#archive-heading">過去分を見る</a>', page)
        self.assertNotIn('class="status-strip"', page)
        self.assertNotIn('Markdown版</a>', page)
        self.assertNotIn("今日のピックアップ3件", page)
        self.assertNotIn('id="air-quality-heading"', page)
        self.assertNotIn("毎朝収集・要約", page)
        self.assertNotIn("今日を除く直近日を比較", page)
        self.assertIn("直近7日のまとめ", page)
        self.assertIn("recent-headline-list", page)
        self.assertIn("font-size: 1.65rem", page)

    def test_air_quality_observations_and_forecasts_are_separate_from_news(self) -> None:
        day = self.parse_sample()
        for page in (builder.render_daily_page(day, is_home=True),):
            self.assertEqual(page.count('id="air-quality-heading"'), 1)
            self.assertIn(f'href="{builder.APIMS_URL}"', page)
            self.assertIn(f'href="{builder.MYCMAQ_URL}"', page)
            self.assertIn("APIMSの観測値を見る", page)
            self.assertIn("MyCMAQの予報を見る", page)
            self.assertIn("観測値と予報は異なります", page)
            self.assertNotIn("今日のヘイズ予報", page)
        self.assertEqual(len(day.items), 2)
        self.assertNotIn('id="air-quality-heading"', builder.render_html([day]))
        self.assertNotIn('id="air-quality-heading"', builder.render_daily_page(day))

    def test_air_quality_links_appear_only_on_index(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            news_dir = Path(directory)
            for date in ("2026-10-11", "2026-10-12"):
                (news_dir / f"{date}.md").write_text(DISPLAY_CATEGORY_MARKDOWN, encoding="utf-8")
            with patch.object(builder, "NEWS_DIR", news_dir), patch.object(builder, "OUTPUT_PATH", news_dir / "index.html"):
                self.assertEqual(builder.main(), 0)
            self.assertIn('id="air-quality-heading"', (news_dir / "index.html").read_text(encoding="utf-8"))
            home = (news_dir / "index.html").read_text(encoding="utf-8")
            archive = (news_dir / "archive.html").read_text(encoding="utf-8")
            self.assertIn('<h1>更新時刻は記録されていません</h1>', home)
            self.assertIn('href="./archive.html" aria-label="過去のニュース"', home)
            self.assertIn('href="./2026-10-12.md" aria-label="Markdown版"', home)
            self.assertIn('href="./index.html">← 今日のニュースまとめ</a>', archive)
            self.assertIn('href="./2026-10-11.html"', archive)
            self.assertNotIn('id="air-quality-heading"', (news_dir / "2026-10-12.html").read_text(encoding="utf-8"))
            self.assertNotIn('id="air-quality-heading"', (news_dir / "2026-10-11.html").read_text(encoding="utf-8"))

    def test_home_updates_to_newest_day_and_preserves_older_daily_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            news_dir = Path(directory)
            (news_dir / "2026-10-12.md").write_text('更新時点：2026-10-12T07:49:00+08:00\n\n' + DISPLAY_CATEGORY_MARKDOWN, encoding="utf-8")
            with patch.object(builder, "NEWS_DIR", news_dir), patch.object(builder, "OUTPUT_PATH", news_dir / "index.html"):
                builder.main()
                self.assertIn('<h1>2026年10月12日 07:49 MYT 更新</h1>', (news_dir / "index.html").read_text(encoding="utf-8"))
                (news_dir / "2026-10-13.md").write_text('更新時点：2026-10-13T08:10:00+08:00\n\n' + DISPLAY_CATEGORY_MARKDOWN, encoding="utf-8")
                builder.main()
            home = (news_dir / "index.html").read_text(encoding="utf-8")
            self.assertIn('<h1>2026年10月13日 08:10 MYT 更新</h1>', home)
            self.assertIn('href="./2026-10-13.md"', home)
            self.assertIn('class="site-name"><img src="./apple-touch-icon-180-v1.png"', home)
            self.assertIn('>マレーシア生活ニュース</span>', home)
            self.assertIn('id="edition-stories"', home)
            self.assertIn('src="./edition-reader.js"', home)
            self.assertIn('href="./edition-reader.css"', home)
            self.assertIn('popovertarget="edition-air"', home)
            self.assertIn('id="edition-air" class="edition-air-menu" popover', home)
            self.assertEqual(home.count('id="air-quality-heading"'), 1)
            self.assertIn('href="./2026-10-12.html"', (news_dir / "archive.html").read_text(encoding="utf-8"))
            self.assertIn('href="./index.html"', (news_dir / "2026-10-12.html").read_text(encoding="utf-8"))

    def test_daily_page_has_short_headline_and_summary_body(self) -> None:
        page = builder.render_daily_page(self.parse_sample())

        self.assertIn("2026年8月20日のニュースまとめ", page)
        self.assertNotIn('class="header-actions"', page)
        self.assertIn('href="./index.html">← マレーシア生活ニュース</a>', page)
        self.assertIn('href="./2026-08-20.md">Markdown版</a>', page)
        self.assertIn("午後は雷雨に注意が必要です。", page)
        self.assertIn("雷雨・大雨に注意", page)
        self.assertIn("運行時間と乗り換え案内が更新されています。", page)
        self.assertIn("出典: Example News", page)
        self.assertNotIn("daily-details", page)
        self.assertNotIn('class="summary-strip"', page)
        self.assertIn('class="category-nav"', page)
        self.assertIn('href="#page-top"', page)
        self.assertIn('aria-label="ページの先頭へ戻る"', page)
        self.assertIn('src="./daily-page.js"', page)
        self.assertNotIn("edition-reader", page)

    def test_daily_page_map_links_places_to_articles(self) -> None:
        markdown = """【暮らしに関わる更新】

- 見出し：ジョホール州の学校再開
- 概要：ジョホール州では再開を段階的に進める。
- 出典元URL：https://example.test/johor

- 見出し：タワウで給水障害
- 概要：サバ州のタワウで給水に支障が出た。
- 出典元URL：https://example.test/tawau

- 見出し：全国向けの案内
- 概要：申請をオンラインで受け付ける。
- 出典元URL：https://example.test/national
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "2026-10-26.md"
            path.write_text(markdown, encoding="utf-8")
            page = builder.render_daily_page(builder.parse_markdown(path))

        self.assertEqual(page.count('id="news-map"'), 1)
        self.assertIn('<section class="location-map"', page)
        self.assertNotIn('<details class="location-map"', page)
        self.assertIn('data-place-key="johor"', page)
        self.assertIn('data-place-key="tawau"', page)
        self.assertIn('href="#article-2"', page)
        self.assertIn('id="article-2"', page)
        self.assertIn('class="place-link" data-place-key="tawau"', page)
        self.assertNotIn('data-place-key="national"', page)
        self.assertIn('src="./location-map.js"', page)
        self.assertIn('https://www.openstreetmap.org/copyright', page)

    def test_daily_page_without_known_places_has_no_map(self) -> None:
        page = builder.render_daily_page(self.parse_sample())
        self.assertNotIn('id="news-map"', page)
        self.assertNotIn('src="./location-map.js"', page)

    def test_place_names_and_article_titles_remain_escaped(self) -> None:
        item = builder.NewsItem(
            category="【暮らしに関わる更新】",
            headline="タワウ <script>alert(1)</script>",
            conclusion="タワウで給水障害。",
        )
        day = builder.NewsDay(
            date="2026-10-26", path=Path("2026-10-26.md"), conclusions=[],
            items=[item], category_counts={}, processed_count="1",
            summarized_count="1", failed_sources="なし",
        )
        page = builder.render_daily_page(day)
        self.assertIn("タワウ &lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)

    def test_editorial_short_headline_is_used_without_heuristic_rewrite(self) -> None:
        day = self.parse_sample()
        self.assertEqual(day.items[0].short_headline, "雷雨・大雨に注意")
        self.assertEqual(builder.display_short_headline(day.items[0]), "雷雨・大雨に注意")

    def test_recent_day_lists_at_most_three_full_headlines(self) -> None:
        items = [
            builder.NewsItem(
                category="【暮らしに関わる更新】",
                conclusion=f"長い要約本文 {index}",
                headline=f"通常見出し{index}",
                short_headline=f"短見出し{index}",
            )
            for index in range(1, 7)
        ]
        day = builder.NewsDay(
            date="2026-08-28",
            path=Path("2026-08-28.md"),
            conclusions=[item.conclusion for item in items],
            items=items,
            category_counts={"【暮らしに関わる更新】": 6, "【社会・経済の動き】": 0},
            processed_count="6",
            summarized_count="6",
            failed_sources="なし",
        )

        html = builder.render_recent_day(day)

        self.assertIn('class="recent-day-row"', html)
        self.assertIn('<ol class="recent-headline-list">', html)
        for index in range(1, 4):
            self.assertIn(f"<li>通常見出し{index}</li>", html)
        for index in range(4, 7):
            self.assertNotIn(f"通常見出し{index}", html)
        for index in range(1, 7):
            self.assertNotIn(f"短見出し{index}", html)
        self.assertNotIn("長い要約本文", html)
        self.assertIn('aria-label="カテゴリ別件数"', html)
        self.assertNotIn('class="recent-status"', html)
        self.assertNotIn("失敗なし", html)
        self.assertIn('href="./2026-08-28.html">その日のまとめ</a>', html)

        day.failed_sources = "Example News"
        failed_html = builder.render_recent_day(day)
        self.assertIn('失敗: Example News', failed_html)
        self.assertNotIn('6件 /', failed_html)

    def test_today_section_omits_category_order_description(self) -> None:
        html = builder.render_html([self.parse_sample()])
        self.assertNotIn("暮らしに関わる更新、社会・経済の動きの順に表示", html)

    def test_daily_html_keeps_fallback_heading_and_source_aligned(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "2026-08-27.md"
            path.write_text(SHIFT_MARKDOWN, encoding="utf-8")
            day = builder.parse_markdown(path)

        self.assertEqual(
            [item.short_headline for item in day.items],
            ["速報記事", "生活記事", "記事詳細は出典へ", "市場記事"],
        )
        html = builder.render_daily_page(day)
        fallback = html.index("<h3>記事詳細は出典へ</h3>")
        market = html.index("<h3>市場記事</h3>")
        self.assertLess(fallback, market)
        self.assertIn("https://example.test/fallback", html[fallback:market])
        self.assertNotIn("https://example.test/market", html[fallback:market])

    def test_v3_routes_full_headline_to_every_display_surface(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "2026-09-03.md"
            path.write_text(V3_MARKDOWN, encoding="utf-8")
            day = builder.parse_markdown(path)

        first = day.items[0]
        self.assertEqual(first.headline, "気象局、複数地域に雷雨と大雨を警戒")
        self.assertEqual(first.short_headline, "複数地域で雷雨に警戒")
        self.assertEqual(builder.display_full_headline(first), first.headline)
        self.assertEqual(builder.display_short_headline(first), first.short_headline)
        card = builder.render_item_card(first)
        self.assertIn(first.headline, card)
        self.assertIn(first.conclusion, card)
        self.assertNotIn(first.source, card)
        self.assertNotIn(first.source_url, card)
        self.assertNotIn("item-category", card)
        recent = builder.render_recent_day(day)
        self.assertIn(first.headline, recent)
        self.assertNotIn(first.short_headline, recent)
        self.assertIn(first.headline, builder.render_daily_page(day))

    def test_parser_accepts_the_two_public_display_categories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "2026-09-22.md"
            path.write_text(DISPLAY_CATEGORY_MARKDOWN, encoding="utf-8")
            day = builder.parse_markdown(path)

        self.assertEqual(
            [item.category for item in day.items],
            ["【暮らしに関わる更新】", "【社会・経済の動き】"],
        )
        self.assertEqual(day.category_counts["【暮らしに関わる更新】"], 1)
        self.assertEqual(day.category_counts["【社会・経済の動き】"], 1)

    def test_top_page_uses_compact_recent_day_rows(self) -> None:
        page = builder.render_html([self.parse_sample(), self.parse_sample()])

        self.assertIn('class="recent-day-row"', page)
        self.assertNotIn('class="recent-card"', page)
        self.assertIn("grid-template-columns: minmax(11rem, 0.8fr)", page)

    def test_all_monthly_archives_start_closed_and_keep_daily_links(self) -> None:
        days = []
        for date in ("2026-11-01", "2026-10-15", "2026-09-20"):
            day = self.parse_sample()
            day.date = date
            day.path = Path(f"{date}.md")
            days.append(day)
        archive = builder.render_archive(days)
        self.assertEqual(archive.count('<details class="archive-month">'), 3)
        self.assertNotIn('<details class="archive-month" open>', archive)
        for day in days:
            self.assertIn(f'href="./{day.date}.html"', archive)

    def test_source_only_entries_are_not_cards_but_remain_on_daily_page(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "2026-09-04.md"
            path.write_text(SOURCE_ONLY_MARKDOWN, encoding="utf-8")
            day = builder.parse_markdown(path)

        self.assertEqual(len(day.items), 2)
        self.assertEqual(len(day.source_only_items), 1)
        self.assertEqual(day.source_only_items[0].title, "Bursa Malaysia ends higher after BNM holds OPR")
        daily = builder.render_daily_page(day)
        index = builder.render_html([day])
        self.assertIn("原文のみ", daily)
        self.assertIn("Bursa Malaysia ends higher after BNM holds OPR", daily)
        self.assertIn("https://example.test/bursa", daily)
        self.assertNotIn("Bursa Malaysia ends higher after BNM holds OPR", index)


if __name__ == "__main__":
    unittest.main()
