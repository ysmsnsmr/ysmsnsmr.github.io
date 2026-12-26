from __future__ import annotations
#!/usr/bin/env python3
import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from malaysia_news_design_tokens import MALAYSIA_NEWS_FONT_LINK, MALAYSIA_NEWS_TOKENS_CSS
from malaysia_news_disaster_display import article_key, load_labels
from malaysia_related_display import load_groups
from malaysia_news_places import ALIASES, Place, find_places
from malaysia_news_display_categories import (
    DISPLAY_CATEGORIES,
    MARKDOWN_CATEGORIES,
    display_category_for_legacy,
)


MYT = timezone(timedelta(hours=8))
NEWS_DIR = Path("news/malaysia")
OUTPUT_PATH = NEWS_DIR / "index.html"
CATEGORIES = DISPLAY_CATEGORIES
SOURCE_ONLY_HEADER = "【原文のみ】"
RELATED_HEADING = "同じ出来事の報道"
LEGACY_PICKUP_HEADLINE_MAX_WIDTH = 15.5
RECENT_HEADLINE_LIMIT = 3
APIMS_URL = "https://eqms.doe.gov.my/apims/main"
MYCMAQ_URL = "https://mycmaq.met.gov.my/"


def shortcut_icon_head() -> str:
    return '''<meta name="theme-color" content="#006b5f">
  <meta name="apple-mobile-web-app-title" content="MY生活ニュース">
  <link rel="icon" type="image/png" sizes="32x32" href="./favicon-32-v1.png">
  <link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon-180-v1.png">
  <link rel="apple-touch-icon" sizes="167x167" href="./apple-touch-icon-167-v1.png">
  <link rel="apple-touch-icon" sizes="152x152" href="./apple-touch-icon-152-v1.png">
  <link rel="manifest" href="./site.webmanifest">'''


@dataclass
class NewsItem:
    category: str
    conclusion: str = ""
    headline: str = ""
    short_headline: str = ""
    summary_points: list[str] = field(default_factory=list)
    what_happened: str = ""
    life_impact: str = ""
    next_action: str = ""
    source: str = ""
    source_url: str = ""

    @property
    def is_display_ready(self) -> bool:
        return bool(self.category and self.conclusion)


@dataclass
class SourceOnlyItem:
    title: str
    source: str
    source_url: str


@dataclass
class NewsDay:
    date: str
    path: Path
    conclusions: list[str]
    items: list[NewsItem]
    category_counts: dict[str, int]
    processed_count: str
    summarized_count: str
    failed_sources: str
    source_only_items: list[SourceOnlyItem] = field(default_factory=list)
    updated_at: datetime | None = None
    display_labels: dict[str, dict] = field(default_factory=dict)
    related_groups: list[list[str]] = field(default_factory=list)


def extract_label(text: str, label: str) -> str:
    match = re.search(rf"^{re.escape(label)}：(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else "不明"


def parse_update_time(text: str) -> datetime | None:
    value = extract_label(text, "更新時点")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed.astimezone(MYT) if parsed.tzinfo else None


def format_update_time(day: NewsDay) -> str:
    if day.updated_at is None:
        return "更新時刻不明"
    value = day.updated_at.astimezone(MYT)
    return f"{value.year}年{value.month}月{value.day}日 {value.hour:02d}:{value.minute:02d} MYT"


def as_of_label(day: NewsDay) -> str:
    return f"{format_update_time(day)} 時点のまとめ" if day.updated_at else "更新時刻は記録されていません"


def parse_markdown(path: Path) -> NewsDay:
    text = path.read_text(encoding="utf-8")
    category_counts = {category: 0 for category in CATEGORIES}
    conclusions: list[str] = []
    items: list[NewsItem] = []
    current_category = ""
    current_item: NewsItem | None = None
    pending_headline = ""
    pending_short_headline = ""
    source_only_items: list[SourceOnlyItem] = []
    source_only_title = ""
    source_only_source = ""
    source_only_url = ""
    in_source_only = False

    def flush_item() -> None:
        nonlocal current_item
        if current_item and current_item.is_display_ready:
            items.append(current_item)
        current_item = None

    def flush_source_only_item() -> None:
        nonlocal source_only_title, source_only_source, source_only_url
        if source_only_title or source_only_url:
            source_only_items.append(
                SourceOnlyItem(
                    title=source_only_title or source_only_url,
                    source=source_only_source,
                    source_url=source_only_url,
                )
            )
        source_only_title = ""
        source_only_source = ""
        source_only_url = ""

    optional_labels = {
        "- 短見出し：": "short_headline",
        "- 補足：": "summary_points",
        "- 何が起きた：": "what_happened",
        "- 生活への影響：": "life_impact",
        "- 次アクション：": "next_action",
        "- 出典：": "source",
        "- 出典元URL：": "source_url",
    }

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line in MARKDOWN_CATEGORIES:
            flush_item()
            current_category = display_category_for_legacy(line)
            pending_headline = ""
            pending_short_headline = ""
            in_source_only = False
            continue

        if line == SOURCE_ONLY_HEADER:
            flush_item()
            current_category = ""
            pending_headline = ""
            pending_short_headline = ""
            in_source_only = True
            continue

        if in_source_only:
            if line.startswith("- 原題："):
                flush_source_only_item()
                source_only_title = line[len("- 原題：") :].strip()
            elif line.startswith("- 出典："):
                source_only_source = line[len("- 出典：") :].strip()
            elif line.startswith("- 出典元URL："):
                source_only_url = line[len("- 出典元URL：") :].strip()
                flush_source_only_item()
            continue

        if line.startswith("- 見出し："):
            pending_headline = line[len("- 見出し：") :].strip()
            continue

        if line.startswith("- 短見出し："):
            short_headline = line[len("- 短見出し：") :].strip()
            pending_short_headline = short_headline
            continue

        if line.startswith("- 概要：") or line.startswith("- 結論："):
            flush_item()
            prefix = "- 概要：" if line.startswith("- 概要：") else "- 結論："
            conclusion = line[len(prefix) :].strip()
            if current_category in category_counts:
                category_counts[current_category] += 1
            conclusions.append(conclusion)
            if current_category in CATEGORIES:
                current_item = NewsItem(
                    category=current_category,
                    conclusion=conclusion,
                    headline=pending_headline or pending_short_headline,
                    short_headline=pending_short_headline or pending_headline,
                )
            pending_headline = ""
            pending_short_headline = ""
            continue

        if current_item:
            for prefix, field_name in optional_labels.items():
                if line.startswith(prefix):
                    value = line[len(prefix) :].strip()
                    if field_name == "summary_points":
                        current_item.summary_points.append(value)
                        break
                    previous = getattr(current_item, field_name)
                    setattr(current_item, field_name, f"{previous} {value}".strip())
                    break

    flush_item()
    flush_source_only_item()

    return NewsDay(
        date=path.stem,
        path=path,
        conclusions=conclusions,
        items=items,
        category_counts=category_counts,
        processed_count=extract_label(text, "処理対象件数"),
        summarized_count=extract_label(text, "要約対象件数"),
        failed_sources=extract_label(text, "失敗したソース一覧"),
        source_only_items=source_only_items,
        updated_at=parse_update_time(text),
        display_labels=load_labels(path.with_suffix(".display.json"), text),
        related_groups=load_groups(path.with_suffix(".display.json"), text),
    )


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def headline_width(text: str) -> float:
    return sum(0.5 if ord(character) < 128 else 1.0 for character in text)


def take_headline_width(text: str, max_width: float) -> str:
    result: list[str] = []
    used = 0.0
    for character in text:
        character_width = 0.5 if ord(character) < 128 else 1.0
        if used + character_width > max_width:
            break
        result.append(character)
        used += character_width
    return "".join(result).rstrip("、，,・:： ")


def semantic_headline(text: str) -> str:
    """Turn the long editorial summary into a compact, topic-preserving label."""
    normalized = " ".join(text.split())
    if ("呼吸器" in normalized or ("喘息" in normalized and "上気道感染" in normalized)) and "急増" in normalized:
        return "煙害で呼吸器疾患が急増"
    if "2027年度予算" in normalized and "生活費" in normalized:
        return "27年度予算 生活費対策重視"
    if ("倒壊リスク" in normalized or "老朽化した木" in normalized) and "センサー" in normalized:
        return "KL市 倒木監視にセンサー"
    if "ECOSS" in normalized and "苦情" in normalized and "減少" in normalized:
        return "ECOSSで油隠し苦情減"
    if "テレンガヌ" in normalized and "市場" in normalized and "遵守" in normalized:
        return "テレンガヌ 5市場が遵守認定"
    if "留学生" in normalized and "経済効果" in normalized:
        return "留学生が経済効果2百億RM"

    first_sentence = re.split(r"[。.!！?？]", normalized, maxsplit=1)[0]
    first_sentence = re.sub(r"（[^）]*）", "", first_sentence)
    first_sentence = re.sub(r"^.+?は、", "", first_sentence)
    first_sentence = re.sub(r"と(?:発表|説明|述べ)しました?$", "", first_sentence)
    return first_sentence.strip()


def shorten_pickup_headline(text: str, limit: float = LEGACY_PICKUP_HEADLINE_MAX_WIDTH) -> str:
    compact = semantic_headline(text)
    if headline_width(compact) <= limit:
        return compact
    truncated = take_headline_width(compact, limit - 1.0)
    return f"{truncated}…"


def legacy_display_headline(item: NewsItem) -> str:
    """Keep compact historical Markdown readable without changing new entries."""
    if item.short_headline and headline_width(item.short_headline) <= LEGACY_PICKUP_HEADLINE_MAX_WIDTH:
        return item.short_headline
    return shorten_pickup_headline(item.conclusion)


def display_short_headline(item: NewsItem) -> str:
    if item.short_headline:
        return item.short_headline
    if item.headline:
        return item.headline
    return legacy_display_headline(item)


def display_full_headline(item: NewsItem) -> str:
    if item.headline:
        return item.headline
    if item.short_headline:
        return item.short_headline
    return legacy_display_headline(item)


def item_summary_body(item: NewsItem) -> str:
    parts = [item.conclusion, *item.summary_points, item.what_happened, item.life_impact, item.next_action]
    unique_parts: list[str] = []
    for part in parts:
        normalized = part.strip()
        if normalized and normalized not in unique_parts:
            unique_parts.append(normalized)
    return " ".join(unique_parts)


def markdown_link(day: NewsDay) -> str:
    return f"./{esc(day.path.name)}"


def daily_page_link(day: NewsDay) -> str:
    return f"./{esc(day.date)}.html"


def format_date(date_text: str) -> str:
    try:
        parsed = datetime.strptime(date_text, "%Y-%m-%d")
    except ValueError:
        return date_text
    return f"{parsed.year}年{parsed.month}月{parsed.day}日"


def format_month(date_text: str) -> str:
    try:
        parsed = datetime.strptime(date_text, "%Y-%m-%d")
    except ValueError:
        return "日付不明"
    return f"{parsed.year}年{parsed.month}月"


def format_count(value: str) -> str:
    if value == "不明" or value.endswith("件"):
        return value
    return f"{value}件"


def category_label(category: str) -> str:
    return category.strip("【】")


DAILY_CATEGORY_LABELS = dict(zip(CATEGORIES, ("暮らし", "社会・経済")))


def ordered_items(day: NewsDay) -> list[NewsItem]:
    return [
        item
        for category in CATEGORIES
        for item in day.items
        if item.category == category and item.is_display_ready
    ]


def render_counts(day: NewsDay) -> str:
    parts = []
    for category in CATEGORIES:
        parts.append(
            f'<span class="count-pill"><span>{esc(category_label(category))}</span>'
            f"<strong>{day.category_counts.get(category, 0)}</strong></span>"
        )
    return "\n".join(parts)


def render_conclusions(day: NewsDay, limit: int = 3) -> str:
    if not day.conclusions:
        return '<p class="muted">見出しを抽出できませんでした。</p>'
    items = "\n".join(f"<li>{esc(conclusion)}</li>" for conclusion in day.conclusions[:limit])
    return f"<ol>{items}</ol>"


def render_status_chips(day: NewsDay, generated: str) -> str:
    chips = [
        ("更新", generated),
        ("処理対象", format_count(day.processed_count)),
        ("要約対象", format_count(day.summarized_count)),
        ("失敗ソース", day.failed_sources),
    ]
    status = "\n".join(
        f'<span class="status-chip"><span>{esc(label)}</span><strong>{esc(value)}</strong></span>'
        for label, value in chips
    )
    return f"""
    <div class="status-strip" aria-label="更新状況と集計">
      {status}
      {render_counts(day)}
      <a class="markdown-link" href="{markdown_link(day)}">Markdown版</a>
    </div>
    """


def render_air_quality_links() -> str:
    return f"""
    <section class="air-quality-links" aria-labelledby="air-quality-heading">
      <div>
        <h2 id="air-quality-heading">大気情報（公式）</h2>
        <p>観測値と予報は異なります。地域・更新時刻をご確認ください。</p>
      </div>
      <div class="air-quality-actions">
        <a href="{esc(APIMS_URL)}">APIMSの観測値を見る</a>
        <a href="{esc(MYCMAQ_URL)}">MyCMAQの予報を見る</a>
      </div>
    </section>
    """


def render_item_card(item: NewsItem) -> str:
    headline = display_full_headline(item)
    dek = f'<p class="focus-dek">{esc(item.conclusion)}</p>' if item.conclusion else ""
    return f"""
        <article class="focus-card">
          <h3>{esc(headline)}</h3>
          {dek}
        </article>
    """


def render_latest_items(day: NewsDay) -> str:
    selected = ordered_items(day)[:3]
    if not selected:
        return f"""
        <div class="fallback-list">
          <h3>今日の要点</h3>
          {render_conclusions(day)}
        </div>
        """
    return "\n".join(render_item_card(item) for item in selected)


def render_latest_summary(day: NewsDay) -> str:
    failed = ""
    if day.failed_sources and day.failed_sources != "なし":
        failed = f'<p class="failed">失敗ソース: {esc(day.failed_sources)}</p>'

    return f"""
      <article class="today-panel">
        <div class="today-head">
          <div>
            <p class="eyebrow">Latest</p>
            <h2>{esc(format_date(day.date))}</h2>
            <p class="muted">期限付きの警報・運行案内は掲載時点の記録です。現在の発表は出典で確認してください。</p>
          </div>
        </div>
        <div class="focus-grid">
          {render_latest_items(day)}
        </div>
        <div class="today-footer">
          <a class="primary-link" href="{daily_page_link(day)}">すべて読む</a>
        </div>
        {failed}
      </article>
    """


def render_recent_day(day: NewsDay) -> str:
    headlines = [
        display_full_headline(item)
        for item in ordered_items(day)[:RECENT_HEADLINE_LIMIT]
    ]
    if not headlines:
        headlines = [
            shorten_pickup_headline(point)
            for point in day.conclusions[:RECENT_HEADLINE_LIMIT]
        ]
    if headlines:
        headline_list = "<ol class=\"recent-headline-list\">" + "\n".join(
            f"<li>{esc(headline)}</li>" for headline in headlines
        ) + "</ol>"
    else:
        headline_list = '<p class="muted">見出しを抽出できませんでした。</p>'

    failed = ""
    if day.failed_sources and day.failed_sources != "なし":
        failed = f'<p class="recent-status">失敗: {esc(day.failed_sources)}</p>'

    return f"""
        <article class="recent-day-row">
          <div class="recent-day-meta">
            <h3>{esc(format_date(day.date))}</h3>
            <div class="counts compact-counts" aria-label="カテゴリ別件数">
              {render_counts(day)}
            </div>
            {failed}
          </div>
          <div class="recent-day-headlines">
            {headline_list}
          </div>
          <a class="open-link recent-day-link" href="{daily_page_link(day)}">その日のまとめ</a>
        </article>
    """


def render_recent(days: list[NewsDay]) -> str:
    if not days:
        return '<p class="muted">比較できる直近日はまだありません。</p>'
    return "\n".join(render_recent_day(day) for day in days)


def render_archive(days: list[NewsDay]) -> str:
    if not days:
        return '<p class="muted">過去の記事はまだありません。</p>'

    grouped: dict[str, list[NewsDay]] = {}
    for day in days:
        grouped.setdefault(format_month(day.date), []).append(day)

    groups = []
    for month, month_days in grouped.items():
        rows = "\n".join(
            f"""
            <li>
              <a href="{daily_page_link(day)}">{esc(format_date(day.date))}</a>
              <span>{esc(format_count(day.summarized_count))}</span>
              <span>{esc(day.failed_sources)}</span>
            </li>
            """
            for day in month_days
        )
        groups.append(
            f"""
            <details class="archive-month">
              <summary>
                <span>{esc(month)}</span>
                <span>{len(month_days)}日分</span>
              </summary>
              <ul class="archive-list">
                {rows}
              </ul>
            </details>
            """
        )
    return "\n".join(groups)


GLOSSARY = {
    "RON95": ("オクタン価95のガソリンです。", ("オクタン価95", "オクタン価が95")),
    "APIMS": ("マレーシアの大気汚染指数を公開するシステムです。", ("大気汚染指数管理システム",)),
    "MENTARI": ("マレーシアの地域精神保健センターです。", ("地域精神保健センター",)),
}


def render_daily_item(item: NewsItem, position: int) -> str:
    if item.source_url:
        source_label = item.source or "出典を開く"
        source = f'<a class="source-link" href="{esc(item.source_url)}">出典: {esc(source_label)}</a>'
    elif item.source:
        source = f'<p class="source-note">出典: {esc(item.source)}</p>'
    else:
        source = ""

    headline = display_full_headline(item)
    summary = item_summary_body(item)
    places = find_places(f"{headline} {summary}")
    article_text = f"{headline} {summary}"
    terms = {term for term, (_, definitions) in GLOSSARY.items()
             if not any(definition in article_text for definition in definitions)}
    seen_terms: set[str] = set()
    return f"""
      <article class="daily-item" id="article-{position}">
        <h3>{render_place_links(headline, places, terms, seen_terms, position)}</h3>
        <p class="daily-summary">{render_place_links(summary, places, terms, seen_terms, position)}</p>

        {source}
      </article>
    """


def render_place_links(text: str, places: list[Place], terms: set[str] | None = None,
                       seen_terms: set[str] | None = None, position: int = 0) -> str:
    terms = terms or set()
    if seen_terms is None:
        seen_terms = set()
    if not places and not terms:
        return esc(text)
    selected = {place.key for place in places}
    aliases = [alias for alias, place in ALIASES if place.key in selected]
    tokens = [(re.escape(alias), len(alias)) for alias in aliases]
    tokens.extend((rf"(?<![A-Za-z0-9_]){re.escape(term)}(?![A-Za-z0-9_])", len(term)) for term in terms)
    pattern = re.compile("|".join(token for token, _ in sorted(tokens, key=lambda entry: -entry[1])))
    by_alias = {alias: place for alias, place in ALIASES}
    parts = []
    previous = 0
    for match in pattern.finditer(text):
        parts.append(esc(text[previous:match.start()]))
        word = match.group()
        if word in terms:
            if word in seen_terms:
                parts.append(esc(word))
            else:
                seen_terms.add(word)
                explanation = GLOSSARY[word][0]
                popover_id = f"term-{position}-{word.lower()}"
                parts.append(
                    f'<button type="button" class="term-trigger" popovertarget="{popover_id}" '
                    f'title="{esc(explanation)}" aria-label="{esc(word)}の説明">{esc(word)}'
                    f'<span aria-hidden="true" class="term-icon">?</span></button>'
                    f'<span popover id="{popover_id}" class="term-popover">'
                    f'<strong>{esc(word)}</strong> {esc(explanation)}</span>'
                )
        else:
            place = by_alias[word]
            parts.append(
                f'<a class="place-link" data-place-key="{place.key}" '
                f'href="https://www.openstreetmap.org/?mlat={place.latitude}&amp;mlon={place.longitude}'
                f'#map={place.zoom}/{place.latitude}/{place.longitude}" '
                f'title="{esc(place.label)}の概略位置を地図で見る">{esc(word)}</a>'
            )
        previous = match.end()
    parts.append(esc(text[previous:]))
    return "".join(parts)


def render_location_map(day: NewsDay) -> str:
    grouped: dict[str, tuple[Place, list[tuple[int, str]]]] = {}
    for position, item in enumerate(ordered_items(day), start=1):
        headline = display_full_headline(item)
        for place in find_places(f"{headline} {item_summary_body(item)}"):
            if place.key not in grouped:
                grouped[place.key] = (place, [])
            grouped[place.key][1].append((position, headline))
    if not grouped:
        return ""

    rows = []
    for place, articles in grouped.values():
        links = "\n".join(
            f'<li><a href="#article-{position}">{esc(headline)}</a></li>'
            for position, headline in articles
        )
        rows.append(
            f'<li class="map-place" data-place-key="{place.key}" '
            f'data-lat="{place.latitude}" data-lon="{place.longitude}" data-zoom="{place.zoom}">'
            f'<strong>{esc(place.label)}</strong><ul>{links}</ul></li>'
        )
    place_rows = "\n".join(rows)
    return f"""
    <section class="location-map" id="news-map" aria-labelledby="map-heading">
      <h2 id="map-heading">記事の場所を地図で見る <span>{len(grouped)}地域</span></h2>
      <p class="map-note">地図の印は地域の概略位置です。記事の発生地点を示すものではありません。地図データ: <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></p>
      <div class="map-layout">
        <div id="location-map-canvas" role="region" aria-label="記事に登場する地域の地図"></div>
        <div class="map-index"><h2>地域と記事</h2><ul>{place_rows}</ul></div>
      </div>
      <p id="location-map-status" class="map-status" hidden>地図を読み込めませんでした。右の地域一覧から記事を開けます。</p>
    </section>
    """


def display_label(day: NewsDay, item: NewsItem) -> dict:
    key = article_key(display_full_headline(item), item_summary_body(item), item.source_url)
    return day.display_labels.get(key, {})


def related_items(day: NewsDay) -> list[list[tuple[int, NewsItem]]]:
    indexed = {article_key(display_full_headline(item), item_summary_body(item), item.source_url): (i, item)
               for i, item in enumerate(ordered_items(day), 1)}
    groups = []
    used = set()
    for keys in day.related_groups:
        if len(keys) < 2 or any(key not in indexed or key in used for key in keys) or len(set(keys)) != len(keys):
            return []
        groups.append(sorted((indexed[key] for key in keys), key=lambda pair: pair[0]))
        used.update(keys)
    return sorted(groups, key=lambda group: group[0][0])


def related_positions(day: NewsDay) -> set[int]:
    return {i for group in related_items(day) for i, _ in group}


def disaster_items(day: NewsDay) -> list[tuple[int, NewsItem]]:
    candidates = [(i, item) for i, item in enumerate(ordered_items(day), 1)
                  if i not in related_positions(day) and display_label(day, item).get("kind") in {"damage", "warning", "disruption"}]
    impact_order = {"disruption": 0, "warning": 1, "damage": 2}
    return sorted(candidates, key=lambda pair: (
        display_label(day, pair[1]).get("area") != "klang_valley",
        impact_order[display_label(day, pair[1])["kind"]], pair[0],
    ))


def statement_items(day: NewsDay) -> list[tuple[int, NewsItem]]:
    # The existing editorial order, not the speaker's rank, selects representatives.
    return [(i, item) for i, item in enumerate(ordered_items(day), 1)
            if i not in related_positions(day) and display_label(day, item).get("kind") == "political_statement"]


def render_group_story(day: NewsDay, item: NewsItem, position: int, group: str) -> str:
    label = display_label(day, item)
    region = "Klang Valley周辺" if group == "disaster" and label.get("area") == "klang_valley" else ""
    region_label = f'<span class="disaster-region">{region}</span>' if region else ""
    # Preserve the original article ID and full content inside the disclosure.
    return (f'<details class="{group}-story"><summary>{region_label}'
            f'<span>{esc(display_full_headline(item))}</span></summary>'
            f'{render_daily_item(item, position)}</details>')


def render_headline_group(day: NewsDay, items: list[tuple[int, NewsItem]], group: str, title: str) -> str:
    if not items:
        return ""
    visible = "".join(render_group_story(day, item, i, group) for i, item in items[:3])
    remaining = items[3:]
    more = ""
    if remaining:
        rows = "".join(render_group_story(day, item, i, group) for i, item in remaining)
        more = (f'<details class="{group}-more"><summary>関連ニュースをさらに読む '
                f'{len(remaining)}件</summary>{rows}</details>')
    return (f'<section class="{group}-group" aria-labelledby="{group}-heading">'
            f'<div class="{group}-heading"><h2 id="{group}-heading">{esc(title)}</h2>'
            f'<span>{len(items)}件</span></div>{visible}{more}</section>')


def render_disaster_group(day: NewsDay) -> str:
    return render_headline_group(day, disaster_items(day), "disaster", "災害関連")


def render_daily_sections(day: NewsDay) -> str:
    sections = []
    groups = related_items(day)
    grouped_positions = {i for i, _ in disaster_items(day) + statement_items(day)} | related_positions(day)
    related = ""
    if groups:
        blocks = []
        for group in groups:
            rows = "".join(render_daily_item(item, i) for i, item in group)
            blocks.append(f'<details class="related-group"><summary>{esc(display_full_headline(group[0][1]))}'
                          f' <span>関連記事 {len(group)}件</span></summary>{rows}</details>')
        related = f'<section aria-labelledby="related-heading"><h2 id="related-heading">{RELATED_HEADING}</h2>' + "".join(blocks) + "</section>"
    indexed = list(enumerate(ordered_items(day), 1))
    for category in CATEGORIES:
        category_items = [(i, item) for i, item in indexed
                          if item.category == category and i not in grouped_positions]
        if grouped_positions and not category_items:
            continue
        if category_items:
            cards = [render_daily_item(item, i) for i, item in category_items]
            content = "\n".join(cards)
        else:
            content = '<p class="muted">このカテゴリの掲載はありません。</p>'
        category_id = f"category-{CATEGORIES.index(category) + 1}"
        sections.append(
            f"""
            <section class="daily-category" aria-labelledby="{category_id}">
              <div class="daily-category-head">
                <h2 id="{category_id}">{esc(DAILY_CATEGORY_LABELS[category])}</h2>
                <span>{len(category_items) if grouped_positions else day.category_counts.get(category, 0)}件</span>
              </div>
              <div class="daily-item-list">
                {content}
              </div>
            </section>
            """
        )
    statements = render_headline_group(day, statement_items(day), "statement", "政治・行政の発言")
    return render_disaster_group(day) + "\n".join(sections) + related + statements


def render_category_navigation(day: NewsDay) -> str:
    grouped = disaster_items(day)
    statements = statement_items(day)
    grouped_positions = {i for i, _ in grouped + statements} | related_positions(day)
    links = [f'<a href="#disaster-heading">災害関連 {len(grouped)}件</a>'] if grouped else []
    for i, category in enumerate(CATEGORIES, 1):
        count = sum(item.category == category and position not in grouped_positions
                    for position, item in enumerate(ordered_items(day), 1))
        if not grouped_positions:
            count = day.category_counts.get(category, 0)
        if count or not grouped_positions:
            links.append(f'<a href="#category-{i}">{esc(DAILY_CATEGORY_LABELS[category])} {count}件</a>')
    if related_positions(day):
        links.append(f'<a href="#related-heading">{RELATED_HEADING} {len(related_positions(day))}件</a>')
    if statements:
        links.append(f'<a href="#statement-heading">政治・行政の発言 {len(statements)}件</a>')
    return "".join(links)


def render_source_only_section(day: NewsDay) -> str:
    if not day.source_only_items:
        return ""
    rows = "\n".join(
        f'''<li>
          <span class="source-only-title">原題：{esc(item.title)}</span>
          <span class="source-only-meta">出典：{esc(item.source or "不明")}</span>
          <a href="{esc(item.source_url)}">原文URL</a>
        </li>'''
        for item in day.source_only_items
    )
    return f'''
            <section class="source-only" aria-labelledby="source-only-heading">
              <div class="daily-category-head">
                <h2 id="source-only-heading">原文のみ</h2>
                <span>{len(day.source_only_items)}件</span>
              </div>
              <ul class="source-only-list">
                {rows}
              </ul>
            </section>
            '''


def render_edition_header(day: NewsDay, *, has_map: bool) -> str:
    air_icon = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12.8 19.6A2 2 0 1 0 14 16H2"/><path d="M17.5 8a2.5 2.5 0 1 1 2 4H2"/><path d="M9.8 4.4A2 2 0 1 1 11 8H2"/></svg>'
    links = []
    air_menu = f'''
      <button type="button" class="edition-air-trigger" popovertarget="edition-air" aria-label="大気情報" title="大気情報">{air_icon}<span>大気情報</span></button>
      <div id="edition-air" class="edition-air-menu" popover>{render_air_quality_links()}</div>'''
    if has_map:
        links.append(("#news-map", "地域から探す", '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/></svg>'))
    links.extend([
        ("./archive.html", "過去のニュース", '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/></svg>'),
        (markdown_link(day), "Markdown版", '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>'),
    ])
    actions = "".join(
        f'<a href="{esc(url)}" aria-label="{label}" title="{label}">{icon}<span>{label.removesuffix("版")}</span></a>'
        for url, label, icon in links
    )
    return f'''
  <header class="edition-masthead">
    <div class="edition-masthead-inner">
      <span class="site-name"><img src="./apple-touch-icon-180-v1.png" alt="" width="44" height="44">マレーシア生活ニュース</span>
      <nav class="edition-links" aria-label="ニュースのナビゲーション">{air_menu}{actions}</nav>
    </div>
  </header>'''


def render_daily_page(day: NewsDay, *, is_home: bool = False) -> str:
    location_map = render_location_map(day)
    sections = render_daily_sections(day)
    reader_css = '<link rel="stylesheet" href="./edition-reader.css">\n' if is_home else ""
    reader_js = '<script src="./edition-reader.js" defer></script>\n' if is_home else ""
    if is_home:
        sections = f'<div id="edition-stories">{sections}</div>'
    markdown_navigation = f'<a class="markdown-link" href="{markdown_link(day)}">Markdown版</a>'
    daily_navigation = f'<a class="back-link" href="./index.html">← マレーシア生活ニュース</a>\n        {markdown_navigation}'
    daily_nav = f'''<nav class="page-nav" aria-label="ページ内ナビゲーション">
        {daily_navigation}
      </nav>'''
    note = '期限付きの警報・運行案内は掲載時点の記録です。現在の発表は出典で確認してください。'
    home_updated = f'{format_update_time(day)} 更新' if day.updated_at else as_of_label(day)
    home_note = '警報・運行案内は掲載時点の情報です。最新情報は出典をご確認ください。'
    header_note = (f'<p class="notice">{home_note}</p>'
                   if is_home else f'<p class="subhead">{esc(as_of_label(day))}。{note}</p>')
    header_title = esc(home_updated) if is_home else f'{esc(format_date(day.date))}のニュースまとめ'
    header_eyebrow = '' if is_home else '<p class="eyebrow">Daily summary</p>'
    home_styles = '''    .site-name { font-size: 1.15rem; font-weight: 750; color: var(--accent-strong); }
    .archive-link { display: inline-flex; align-items: center; min-height: 44px; border: 1px solid var(--line); border-radius: 6px; padding: 6px 14px; background: var(--panel); color: var(--accent-strong); font-size: .9rem; font-weight: 700; text-decoration: none; }
    .air-quality-links { display: flex; justify-content: space-between; gap: 16px; align-items: center; margin-bottom: 24px; border-block: 1px solid var(--line); padding: 14px 0; }
    .air-quality-links h2 { font-size: 1rem; }
    .air-quality-links p { margin: 3px 0 0; color: var(--muted); font-size: .84rem; }
    .air-quality-actions { display: flex; flex-wrap: wrap; gap: 8px 16px; flex: 0 0 auto; font-size: .88rem; }
    @media (max-width: 600px) { .air-quality-links { align-items: flex-start; flex-direction: column; } .air-quality-actions { flex: 1 1 auto; } }
''' if is_home else ''
    home_layout_styles = '''    .page-nav { justify-content: space-between; gap: 12px; margin-bottom: 24px; }
    .header-actions { display: flex; align-items: center; justify-content: flex-end; flex-wrap: wrap; gap: 12px; }
    .eyebrow { letter-spacing: 0; }
    .page-header h1 { font-size: 1.6rem; line-height: 1.3; margin-bottom: 10px; word-break: keep-all; }
    .notice { margin: 6px 0 0; max-width: 680px; color: var(--muted); font-size: .88rem; }
    .page-header { margin-bottom: 20px; }
    .air-quality-links { padding: 12px 0; }
    @media (max-width: 600px) {
      .page-nav { flex-direction: row; flex-wrap: wrap; align-items: center; gap: 12px; }
      .site-name { flex: 1 0 100%; }
      .header-actions { justify-content: flex-start; }
      .page-header h1 { font-size: 1.35rem; }
    }
''' if is_home else ''
    group_styles = '''
    :is(.disaster-heading, .statement-heading) { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
    :is(.disaster-heading, .statement-heading) h2 { font-size: 1.15rem; }
    :is(.disaster-heading, .statement-heading) > span { color: var(--muted); font-size: .85rem; }
    :is(.disaster-story, .statement-story) > summary { position: relative; list-style: none; cursor: pointer; padding: 14px 30px 14px 0; min-height: 44px; font-weight: 700; overflow-wrap: anywhere; }
    :is(.disaster-story, .statement-story, .disaster-more, .statement-more) > summary::-webkit-details-marker { display: none; }
    :is(.disaster-story, .statement-story) > summary::after { content: '+'; position: absolute; right: 4px; top: 14px; color: var(--accent); font-size: 1.2rem; }
    :is(.disaster-story, .statement-story)[open] > summary::after { content: '\\2212'; }
    .disaster-region { display: block; color: var(--accent-strong); font-size: .8rem; font-weight: 400; margin-bottom: 3px; }
    :is(.disaster-story, .statement-story) > .daily-item { border: 0; border-radius: 0; box-shadow: none; background: transparent; padding: 0 0 18px; }
    :is(.disaster-story, .statement-story) > .daily-item > h3 { display: none; }
    :is(.disaster-more, .statement-more) { margin-top: 8px; }
    :is(.disaster-more, .statement-more) > summary { cursor: pointer; list-style: none; min-height: 44px; padding: 8px 0; font-size: .9rem; color: var(--accent); font-weight: 700; }
    :is(.disaster-more, .statement-more) > summary::before { content: '+ '; }
    :is(.disaster-more, .statement-more)[open] > summary::before { content: '\\2212 '; }
    :is(.disaster-story, .statement-story, .disaster-more, .statement-more) > summary:focus-visible { outline: 3px solid var(--focus); outline-offset: 3px; }
''' if disaster_items(day) or statement_items(day) else ''
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(format_date(day.date))}のニュースまとめ | マレーシア生活ニュース</title>
  {MALAYSIA_NEWS_FONT_LINK}
  {shortcut_icon_head()}
  {'''<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="anonymous">''' if location_map else ''}
  <style>
{MALAYSIA_NEWS_TOKENS_CSS}
    .related-group {{ margin: 12px 0 20px; }}
    .related-group > summary {{ cursor: pointer; min-height: 44px; padding: 12px 0; font-weight: 700; overflow-wrap: anywhere; }}
    .related-group > summary span {{ color: var(--muted); font-size: .85rem; font-weight: 400; }}
    .related-group > summary:focus-visible {{ outline: 3px solid var(--focus); outline-offset: 3px; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-sans);
      line-height: 1.7;
    }}
    main {{ width: min(880px, calc(100% - 32px)); margin: 0 auto; padding: 28px 0 56px; }}
    h1, h2, h3, p {{ margin-top: 0; }}
    h1 {{ margin-bottom: 8px; font-size: 1.65rem; line-height: 1.3; }}
    h2 {{ margin: 0; font-size: 1.25rem; }}
    h3 {{ margin: 0; font-size: 1.1rem; line-height: 1.55; overflow-wrap: anywhere; }}
    a {{ color: var(--accent); text-underline-offset: 0.18em; }}
    a:focus-visible {{ outline: 3px solid var(--focus); outline-offset: 3px; border-radius: var(--radius-control); }}
    .page-header {{ margin-bottom: 28px; }}
{home_styles}    .page-nav {{ display: flex; justify-content: space-between; gap: 16px; align-items: center; margin-bottom: 28px; }}
    .back-link {{ font-weight: 700; }}
    .markdown-link {{ color: var(--muted); font-size: .9rem; }}
    .eyebrow {{ margin-bottom: 3px; color: var(--accent); font-size: .78rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; }}
    .subhead {{ max-width: 650px; margin-bottom: 0; color: var(--muted); }}
    .category-nav {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 24px; }}
    .category-nav a {{ border: 1px solid var(--line); border-radius: var(--radius-pill); background: var(--panel); padding: 6px 11px; color: var(--accent-strong); font-size: .9rem; font-weight: 700; text-decoration: none; }}
    section + :is(.daily-category, .disaster-group, .statement-group, .source-only, section[aria-labelledby="related-heading"]) {{ margin-top: 32px; }}
    :is(.daily-category-head, .disaster-heading, .statement-heading, #related-heading) {{ border-bottom: 1px solid var(--line); padding-bottom: 9px; }}
    .daily-category-head {{ display: flex; justify-content: space-between; gap: 12px; align-items: baseline; }}
    .daily-category-head span {{ color: var(--muted); font-size: .9rem; }}
    .daily-item-list {{ display: grid; gap: 12px; margin-top: 12px; }}
    .daily-item {{ border: 1px solid var(--line); border-radius: var(--radius-card); background: var(--panel); padding: 18px; box-shadow: var(--shadow); }}
    .daily-summary {{ margin: 16px 0 0; overflow-wrap: anywhere; }}
    .place-link {{ text-decoration-style: dotted; text-underline-offset: .17em; }}
    .term-trigger {{ display: inline; border: 0; padding: 0; background: none; color: inherit; font: inherit; cursor: pointer; text-decoration: underline; text-decoration-style: dashed; text-decoration-color: #a26236; text-underline-offset: .18em; }}
    .term-trigger:focus-visible {{ outline: 3px solid var(--focus); outline-offset: 3px; }}
    .term-icon {{ display: inline-block; margin-left: .18em; color: #8b4e27; font-size: .7em; vertical-align: super; }}
    .term-popover {{ position: fixed; inset: auto 16px 16px auto; width: min(20rem, calc(100vw - 32px)); margin: 0; border: 1px solid var(--line); border-radius: 6px; padding: 14px 16px; background: var(--panel); color: var(--ink); box-shadow: 0 4px 18px #0003; font-size: .9rem; line-height: 1.6; }}
    .location-map {{ margin: 0 0 26px; border-block: 1px solid var(--line); padding: 12px 0; }}
    .location-map > h2 {{ color: var(--accent-strong); font-size: 1rem; }}
    .location-map > h2 span {{ margin-left: 8px; color: var(--muted); font-size: .86rem; font-weight: 400; }}
    .back-to-top {{ position: fixed; right: max(16px, env(safe-area-inset-right)); bottom: max(16px, env(safe-area-inset-bottom)); z-index: 1001; display: grid; place-items: center; width: 48px; height: 48px; border: 1px solid var(--line); border-radius: 50%; background: var(--accent-strong); color: #fff; box-shadow: var(--shadow); text-decoration: none; font-size: 1.6rem; line-height: 1; }}
    .back-to-top[hidden] {{ display: none; }}
    .map-note {{ margin: 10px 0; color: var(--muted); font-size: .86rem; }}
    .map-layout {{ display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(180px, 1fr); gap: 12px; }}
    #location-map-canvas {{ min-height: 320px; background: var(--panel-subtle); }}
    .map-index {{ max-height: 320px; overflow: auto; padding: 4px 12px; }}
    .map-index h2 {{ font-size: 1rem; }}
    .map-index > ul {{ margin: 8px 0; padding-left: 20px; }}
    .map-place {{ margin-bottom: 10px; }}
    .map-place ul {{ padding-left: 16px; font-size: .84rem; }}
    .map-status {{ margin: 10px 0 0; color: var(--muted); font-size: .86rem; }}
    .leaflet-popup-content a {{ display: block; margin-top: 5px; }}
    .item-asof {{ margin: 10px 0 0; color: var(--muted); font-size: .8rem; }}
    .source-link, .source-note {{ display: block; margin: 16px 0 0; font-size: .88rem; overflow-wrap: anywhere; }}
    .source-note {{ color: var(--muted); }}
    .source-only-list {{ width: 100%; max-width: 100%; margin: 12px 0 0; padding: 0; list-style: none; }}
    .source-only-list li {{ display: block; width: 100%; min-width: 0; max-width: 100%; padding: 12px 0; font-size: .88rem; overflow-wrap: anywhere; }}
    .source-only-title {{ display: block; width: 100%; min-width: 0; max-width: 100%; color: var(--ink); white-space: normal; overflow-wrap: anywhere; word-break: break-all; }}
    .source-only-meta {{ color: var(--muted); font-size: .82rem; }}
    .muted {{ color: var(--muted); }}
    @media (max-width: 600px) {{
      h1 {{ font-size: 1.4rem; }}
      main {{ width: min(100% - 20px, 880px); padding-top: 20px; }}
      .page-nav {{ align-items: flex-start; flex-direction: column; gap: 6px; margin-bottom: 24px; }}
      .daily-item {{ padding: 15px; }}
      .map-layout {{ grid-template-columns: 1fr; }}
      #location-map-canvas {{ min-height: 260px; }}
      .map-index {{ max-height: 170px; padding: 4px 0; }}
    }}
{home_layout_styles}{group_styles}  </style>
{reader_css}</head>
<body>
  {render_edition_header(day, has_map=bool(location_map)) if is_home else ''}
  <main id="page-top" tabindex="-1">
    <header class="page-header">
      {'' if is_home else daily_nav}
      {header_eyebrow}
      <h1>{header_title}</h1>
      {header_note}
    </header>
    <nav class="category-nav" aria-label="カテゴリへ移動">
      {render_category_navigation(day)}
    </nav>
    {location_map}
    {sections}
    {render_source_only_section(day)}
  </main>
  <a class="back-to-top" href="#page-top" aria-label="ページの先頭へ戻る" title="ページの先頭へ戻る" hidden><span aria-hidden="true">↑</span></a>
  <script src="./daily-page.js" defer></script>
{reader_js}{'''<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin="anonymous" defer></script>
<script src="./location-map.js" defer></script>''' if location_map else ''}
</body>
</html>
"""


def render_html(days: list[NewsDay]) -> str:
    recent = days[1:7]
    older = days[7:]
    recent_rows = render_recent(recent).strip()

    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>過去のニュースまとめ | マレーシア生活ニュース</title>
  {MALAYSIA_NEWS_FONT_LINK}
  {shortcut_icon_head()}
  <style>
{MALAYSIA_NEWS_TOKENS_CSS}
    * {{ box-sizing: border-box; }}
    html {{ overflow-x: hidden; }}
    body {{
      margin: 0;
      overflow-x: hidden;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--font-sans);
      line-height: 1.65;
    }}
    main {{
      width: min(1120px, calc(100% - 32px));
      margin: 0 auto;
      padding: 34px 0 56px;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      gap: 24px;
      align-items: flex-start;
      margin-bottom: 18px;
    }}
    h1, h2, h3, p {{ margin-top: 0; }}
    h1 {{
      margin-bottom: 8px;
      font-size: 1.65rem;
      line-height: 1.3;
      letter-spacing: 0;
    }}
    h2 {{
      margin-bottom: 0;
      font-size: 1.25rem;
      line-height: 1.16;
    }}
    h3 {{ margin: 0; font-size: 1rem; line-height: 1.35; }}
    a {{
      color: var(--accent);
      text-decoration-thickness: 0.08em;
      text-underline-offset: 0.18em;
    }}
    a:focus-visible {{
      outline: 3px solid var(--focus);
      outline-offset: 3px;
      border-radius: var(--radius-control);
    }}
    .subhead {{ max-width: 620px; margin-bottom: 0; color: var(--muted); }}
    .archive-back {{ display: inline-flex; align-items: center; min-height: 44px; margin-bottom: 8px; font-weight: 700; }}
    section + section {{ margin-top: 32px; }}
    .section-head {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: baseline;
      margin-bottom: 12px;
    }}
    .section-head h2 {{
      font-size: 1.08rem;
      line-height: 1.3;
    }}
    .section-head p {{
      margin-bottom: 0;
      color: var(--muted);
      font-size: 0.92rem;
    }}
    .status-strip {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 0 0 28px;
      padding: 10px;
      border: 1px solid var(--line);
      border-radius: var(--radius-card);
      background: var(--panel-translucent);
    }}
    .status-chip {{
      display: inline-flex;
      gap: 8px;
      align-items: center;
      min-height: 32px;
      max-width: 100%;
      border: 1px solid var(--line);
      border-radius: var(--radius-pill);
      background: var(--panel);
      padding: 5px 11px;
      font-size: 0.88rem;
    }}
    .status-chip span {{
      color: var(--muted);
      white-space: nowrap;
    }}
    .status-chip strong {{
      min-width: 0;
      color: var(--ink);
      overflow-wrap: anywhere;
    }}
    .today-panel {{
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      padding: 24px;
      box-shadow: var(--shadow);
    }}
    .today-head {{
      margin-bottom: 18px;
    }}
    .focus-grid {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }}
    .today-footer {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin-top: 18px;
    }}
    .today-footer .primary-link {{ grid-column: 2; }}
    .focus-card {{
      min-width: 0;
      border: 1px solid var(--line);
      border-radius: var(--radius-card);
      background: var(--panel-subtle);
      padding: 16px;
    }}
    .focus-card h3 {{
      min-width: 0;
      font-size: 1.04rem;
      line-height: 1.45;
      white-space: normal;
      word-break: normal;
      overflow-wrap: anywhere;
    }}
    .focus-dek {{
      display: -webkit-box;
      margin: 0;
      overflow: hidden;
      color: var(--muted);
      font-size: 0.9rem;
      line-height: 1.5;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 1;
    }}
    .recent-list {{
      display: grid;
      border-top: 1px solid var(--line);
    }}
    .recent-day-row {{
      display: grid;
      grid-template-columns: minmax(11rem, 0.8fr) minmax(0, 2.4fr) auto;
      gap: 20px;
      align-items: start;
      min-width: 0;
      border-bottom: 1px solid var(--line);
      padding: 16px 0;
    }}
    .recent-day-meta h3 {{ font-size: 1rem; }}
    .recent-day-meta .counts {{ margin-top: 8px; }}
    .recent-day-headlines {{ min-width: 0; }}
    .recent-headline-list {{
      display: grid;
      gap: 5px;
      margin: 0;
      padding-left: 1.35em;
    }}
    .recent-headline-list li + li {{ margin-top: 0; }}
    .recent-status {{
      margin: 8px 0 0;
      color: var(--muted);
      font-size: 0.82rem;
    }}
    .recent-day-link {{ align-self: center; }}
    .compact-counts {{ gap: 6px; }}
    .compact-counts .count-pill {{
      min-height: 24px;
      padding: 3px 8px;
      font-size: 0.78rem;
    }}
    .fallback-list {{
      border-top: 1px solid var(--line);
      padding-top: 16px;
    }}
    .fallback-list h3 {{
      margin-bottom: 8px;
      color: var(--accent-strong);
      font-size: 0.95rem;
    }}
    .archive-month {{
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      overflow: hidden;
    }}
    .archive-month + .archive-month {{ margin-top: 10px; }}
    .archive-month summary {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: center;
      cursor: pointer;
      padding: 12px 14px;
      color: var(--accent-strong);
      font-weight: 700;
    }}
    .archive-month summary span + span {{
      color: var(--muted);
      font-size: 0.88rem;
      font-weight: 500;
    }}
    .eyebrow {{
      margin-bottom: 2px;
      color: var(--accent);
      font-size: 0.78rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}
    .primary-link,
    .open-link {{
      flex: 0 0 auto;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 38px;
      border: 1px solid var(--line);
      border-radius: var(--radius-pill);
      padding: 7px 13px;
      background: var(--panel);
      font-size: 0.9rem;
      line-height: 1.2;
      text-decoration: none;
      white-space: nowrap;
    }}
    .primary-link {{
      border-color: var(--accent);
      background: var(--accent);
      color: var(--panel);
      font-weight: 700;
    }}
    .markdown-link {{
      display: inline-flex;
      align-items: center;
      min-height: 32px;
      padding: 4px 8px;
      color: var(--muted);
      font-size: 0.86rem;
      white-space: nowrap;
    }}
    .status-strip .markdown-link {{ margin-left: auto; }}
    .air-quality-links {{ display: flex; justify-content: space-between; gap: 16px; align-items: center; border-block: 1px solid var(--line); padding: 14px 0; }}
    .air-quality-links h2 {{ margin: 0; font-size: 1rem; }}
    .air-quality-links p {{ margin: 3px 0 0; color: var(--muted); font-size: .84rem; }}
    .air-quality-actions {{ display: flex; flex-wrap: wrap; gap: 8px 16px; flex: 0 0 auto; font-size: .88rem; }}
    .counts {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 0;
    }}
    .count-pill {{
      display: inline-flex;
      gap: 8px;
      align-items: center;
      min-height: 28px;
      max-width: 100%;
      border-radius: var(--radius-pill);
      background: var(--accent-soft);
      padding: 4px 10px;
      font-size: 0.88rem;
    }}
    .count-pill span {{ overflow-wrap: anywhere; }}
    .count-pill strong {{ color: var(--accent-strong); }}
    ol {{
      margin: 0;
      padding-left: 1.3rem;
    }}
    li {{
      overflow-wrap: anywhere;
    }}
    li + li {{ margin-top: 6px; }}
    .failed {{
      margin: 14px 0 0;
      color: var(--warn);
      font-weight: 700;
    }}
    .archive-list {{
      list-style: none;
      margin: 0;
      padding: 0;
      border-top: 1px solid var(--line);
    }}
    .archive-list li {{
      display: grid;
      grid-template-columns: minmax(11rem, 1fr) 5rem minmax(8rem, 1fr);
      gap: 12px;
      align-items: center;
      padding: 10px 14px;
    }}
    .archive-list li + li {{ border-top: 1px solid var(--line); }}
    .archive-list span {{ color: var(--muted); }}
    .muted {{ color: var(--muted); }}
    @media (max-width: 760px) {{
      h1 {{ font-size: 1.4rem; }}
      main {{
        width: min(100% - 20px, 1120px);
        padding-top: 24px;
      }}
      header {{
        display: grid;
        gap: 14px;
        align-items: start;
      }}
      .status-strip {{ margin-bottom: 24px; }}
      .status-chip {{
        min-height: 34px;
        white-space: normal;
      }}
      .status-strip .markdown-link {{ margin-left: 0; }}
      .today-panel {{ padding: 18px; }}
      .primary-link {{
        width: 100%;
        min-height: 44px;
      }}
      .focus-grid {{
        grid-template-columns: 1fr;
        gap: 12px;
      }}
      .today-footer {{ grid-template-columns: 1fr; }}
      .today-footer .primary-link {{ grid-column: 1; }}
      .focus-card h3 {{ white-space: normal; }}
      .section-head {{
        display: grid;
        gap: 2px;
      }}
      .air-quality-links {{ align-items: flex-start; flex-direction: column; }}
      .air-quality-actions {{ flex: 1 1 auto; }}
      .recent-list {{
        display: grid;
        margin: 0;
        overflow: visible;
        padding: 0;
      }}
      .recent-day-row {{
        grid-template-columns: 1fr;
        gap: 10px;
        padding: 16px 0;
      }}
      .open-link {{ min-height: 40px; }}
      .recent-day-link {{ width: 100%; min-height: 44px; }}
      .archive-list li {{
        grid-template-columns: 1fr;
        gap: 4px;
        padding: 12px 14px;
      }}
    }}
  </style>
</head>
<body>
  <main>
    <nav aria-label="ページ内ナビゲーション"><a class="archive-back" href="./index.html">← 今日のニュースまとめ</a></nav>
    <header>
      <div>
        <h1>過去のニュースまとめ</h1>
      </div>
    </header>
    <section aria-labelledby="recent-heading">
      <div class="section-head">
        <h2 id="recent-heading">直近7日のまとめ</h2>
      </div>
      <div class="recent-list">
        {recent_rows}
      </div>
    </section>

    <section aria-labelledby="archive-heading">
      <div class="section-head">
        <h2 id="archive-heading">月別アーカイブ</h2>
        <p>過去分を見る</p>
      </div>
      {render_archive(older)}
    </section>
  </main>
</body>
</html>
"""


def main() -> int:
    NEWS_DIR.mkdir(parents=True, exist_ok=True)
    days = [
        parse_markdown(path)
        for path in sorted(NEWS_DIR.glob("*.md"), reverse=True)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", path.stem)
    ]
    archive = "\n".join(line.rstrip() for line in render_html(days).splitlines()) + "\n"
    (NEWS_DIR / "archive.html").write_text(archive, encoding="utf-8")
    home = render_daily_page(days[0], is_home=True) if days else render_html(days)
    OUTPUT_PATH.write_text("\n".join(line.rstrip() for line in home.splitlines()) + "\n", encoding="utf-8")
    for day in days:
        daily_output = NEWS_DIR / f"{day.date}.html"
        daily_rendered = "\n".join(
            line.rstrip() for line in render_daily_page(day).splitlines()
        ) + "\n"
        daily_output.write_text(daily_rendered, encoding="utf-8")
    print(f"Wrote index: {OUTPUT_PATH}")
    print(f"Wrote daily pages: {len(days)}")
    print(f"Indexed days: {len(days)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
