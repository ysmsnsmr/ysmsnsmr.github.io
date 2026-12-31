(async function localizedMetaAdsDetail() {
  "use strict";

  const params = new URLSearchParams(window.location.search);
  if (window.parent !== window && params.get("reader") === "1") {
    document.body.classList.add("reader-embedded");
  }
  const locale = document.documentElement.lang === "ja" ? "ja" : "en";
  const root = locale === "ja" ? "../" : "./";
  const itemId = params.get("id");
  const personalVersions = new Set(["meta-ads-personal-feed/v1", "meta-ads-personal-feed/v2", "meta-ads-personal-feed/v3", "meta-ads-personal-feed/v4", "meta-ads-personal-feed/v5"]);
  const words = locale === "ja" ? {
    official: "Meta公式", unofficial: "非公式", summaryMissing: "要約は利用できません。原文をご確認ください。", statusMachine: "AI生成の要約", statusReviewed: "レビュー済みの要約", statusMissing: "要約なし", original: "原文タイトル", emailOriginal: "原文", copied: "メール用テキストをコピーしました", copyFailed: "コピーできませんでした。ブラウザの権限を確認してください。", published: "発表日", updated: "最終更新日", platform: "対象", unknown: "確認できず", unclassified: "未分類", sourceOfficial: "公式ソースを開く", sourceUnofficial: "非公式ソースを開く", addFavorite: "お気に入りに追加", removeFavorite: "お気に入りから削除", notFound: "記事が見つかりません", notFoundCopy: "この記事は更新または保存期間の終了により、一覧から削除された可能性があります。", invalid: "記事を特定できません", invalidCopy: "一覧へ戻り、もう一度記事を選択してください。", error: "現在の公開内容を表示できません", errorCopy: "公開フィードを読み込めませんでした。しばらくしてからもう一度お試しください。"
  } : {
    official: "Official", unofficial: "Unofficial", summaryMissing: "Summary not available. Review the original source.", statusMachine: "Machine-generated summary", statusReviewed: "Reviewed summary", statusMissing: "Summary not available", original: "Original title", emailOriginal: "Original source", copied: "Email text copied", copyFailed: "Could not copy. Check your browser's clipboard permissions.", published: "Published", updated: "Updated", platform: "Platforms", unknown: "Not found", unclassified: "Unclassified", sourceOfficial: "Open official source", sourceUnofficial: "Open unofficial source", addFavorite: "Add to favorites", removeFavorite: "Remove from favorites", notFound: "Item not found", notFoundCopy: "This item may have been removed after an update or the end of its retention period.", invalid: "Unable to identify the item", invalidCopy: "Return to the feed and select the item again.", error: "The current published content is unavailable", errorCopy: "Please try again later."
  };
  const platformNames = locale === "ja" ? { "meta-platforms": "Metaプラットフォーム全般", "meta-business-sdk": "Meta Business SDK", "marketing-api": "Marketing API", "meta-ads": "Meta Ads" } : { "meta-platforms": "Meta platforms", "meta-business-sdk": "Meta Business SDK", "marketing-api": "Marketing API", "meta-ads": "Meta Ads" };
  words.observed = locale === "ja" ? "初回発見日" : "First found";
  const el = { back: document.querySelector("#back-link"), en: document.querySelector("#locale-en"), ja: document.querySelector("#locale-ja"), notice: document.querySelector("#detail-unofficial-notice"), card: document.querySelector("#detail-card"), heading: document.querySelector("#detail-heading"), title: document.querySelector("#detail-title"), summary: document.querySelector("#detail-summary"), status: document.querySelector("#detail-presentation-status"), original: document.querySelector("#detail-original-title"), facts: document.querySelector("#detail-facts"), references: document.querySelector("#detail-official-references"), referencesList: document.querySelector("#detail-official-references-list"), sourceLink: document.querySelector("#detail-source-link"), copyEmail: document.querySelector("#detail-copy-email"), copyStatus: document.querySelector("#detail-copy-status"), favorite: document.querySelector("#detail-favorite"), error: document.querySelector("#detail-error"), errorTitle: document.querySelector("#detail-error-title"), errorCopy: document.querySelector("#detail-error-copy") };

  function make(tag, className, text) { const node = document.createElement(tag); if (className) node.className = className; if (text !== undefined) node.textContent = text; return node; }
  function safeHttps(value) { try { const url = new URL(value); return url.protocol === "https:" ? url.href : null; } catch { return null; } }
  const engineeringReferencePattern = /^https:\/\/engineering\.fb\.com\/(20\d{2})\/(\d{2})\/(\d{2})\/[a-z0-9-]+\/([a-z0-9-]+)\/$/;
  function engineeringReferenceLabel(value) {
    if (typeof value !== "string") return null;
    const match = engineeringReferencePattern.exec(value);
    if (!match || match[0] !== value) return null;
    const [, year, month, day, slug] = match;
    const stamp = `${year}-${month}-${day}`;
    const date = new Date(`${stamp}T00:00:00Z`);
    if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== stamp) return null;
    return `Engineering at Meta — ${slug.replace(/-/g, " ")} (${stamp})`;
  }
  function safeOfficialReference(value) {
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" || url.username || url.password || url.port || url.search || url.hash) return null;
      const path = url.pathname.replace(/\/$/, "");
      if (url.hostname === "www.facebook.com" && /^\/business\/(?:help\/\d+|news\/[A-Za-z0-9][A-Za-z0-9_-]*)$/.test(path)) return url.href;
      if (url.hostname === "developers.facebook.com" && /^\/blog\/post\/20\d{2}\/(?:0?[1-9]|1[0-2])\/(?:0?[1-9]|[12]\d|3[01])\/[A-Za-z0-9][A-Za-z0-9_-]*$/.test(path)) return url.href;
    } catch { /* Invalid or unsupported URL. */ }
    return null;
  }
  function selectedQuery() {
    const query = new URLSearchParams();
    for (const key of ["id", "q", "tag", "personal-fixture"]) { const value = params.get(key); if (value) query.set(key, value.slice(0, 160)); }
    return query;
  }
  function setHref(element, path, query) { const url = new URL(path, window.location.href); url.search = query.toString(); element.href = `${url.pathname}${url.search}`; }
  function setupNavigation() {
    const listQuery = new URLSearchParams();
    for (const key of ["q", "tag", "personal-fixture"]) { const value = params.get(key); if (value) listQuery.set(key, value.slice(0, 160)); }
    const fromLang = params.get("fromLang");
    const translatedList = ["zh-Hans", "es", "ko"].includes(fromLang);
    if (translatedList) listQuery.set("lang", fromLang);
    setHref(el.back, translatedList ? root : "./", listQuery);
    const fullQuery = selectedQuery();
    setHref(el.en, locale === "ja" ? "../detail.html" : "./detail.html", fullQuery);
    setHref(el.ja, locale === "ja" ? "./detail.html" : "./ja/detail.html", fullQuery);
    const origin = "https://ysmsnsmr.github.io/meta-ads-updates/";
    const enPath = `detail.html${fullQuery.size ? `?${fullQuery}` : ""}`;
    const jaPath = `ja/detail.html${fullQuery.size ? `?${fullQuery}` : ""}`;
    document.querySelector("#canonical-link").href = `${origin}${locale === "ja" ? jaPath : enPath}`;
    document.querySelector("#alternate-en").href = `${origin}${enPath}`;
    document.querySelector("#alternate-ja").href = `${origin}${jaPath}`;
    document.querySelector("#alternate-default").href = `${origin}${enPath}`;
  }
  function presentation(item) {
    const value = item.presentation;
    if (value?.schemaVersion === "meta-ads-personal-feed-presentation/v3") {
      const fields = value.locales?.[locale]?.fields;
      const headline = fields?.shortHeadline;
      const summary = fields?.summary;
      const complete = [headline, summary].every((field) => field?.status === "machine" || field?.status === "reviewed");
      return { status: complete ? "machine" : "missing", shortHeadline: headline?.value || null, summary: summary?.value || null, summaryStatus: summary?.status };
    }
    if (value?.schemaVersion === "meta-ads-personal-feed-presentation/v2") {
      const result = value.locales?.[locale];
      if ((result?.status === "machine" || result?.status === "reviewed") && result.shortHeadline && result.summary) return result;
    }
    if (locale === "ja" && value?.status === "generated" && value.shortHeadlineJa && value.summaryJa) return { status: "machine", shortHeadline: value.shortHeadlineJa, summary: value.summaryJa };
    return { status: "missing", shortHeadline: null, summary: null };
  }
  function appendFact(label, value, fallback) { const wrapper = make("div"); wrapper.append(make("dt", "fact-label", label), make("dd", value ? "" : "not-stated not-stated--plain", value || fallback)); el.facts.append(wrapper); }
  function plain(value) { return String(value || "").replace(/\s+/g, " ").trim(); }
  function emailText(item, source, sourceUrl, result, official) {
    const headline = plain(result.shortHeadline || item.title);
    const parts = [headline];
    const summary = plain(result.summary);
    const summaryStatus = result.summaryStatus || result.status;
    if (summary && (summaryStatus === "machine" || summaryStatus === "reviewed")) {
      parts.push(`${summaryStatus === "reviewed" ? words.statusReviewed : words.statusMachine}\n${summary}`);
    }
    const attribution = locale === "ja"
      ? `${words.emailOriginal}（${official ? words.official : words.unofficial}：${plain(source.name)}）`
      : `${words.emailOriginal} (${official ? words.official : words.unofficial}: ${plain(source.name)})`;
    parts.push(`${attribution}\n${plain(item.title)}\n${sourceUrl}`);
    return parts.join("\n\n");
  }
  function setupEmailCopy(item, source, sourceUrl, result, official) {
    el.copyEmail.addEventListener("click", async () => {
      try {
        if (!navigator.clipboard?.writeText) throw new Error("clipboard unavailable");
        await navigator.clipboard.writeText(emailText(item, source, sourceUrl, result, official));
        el.copyStatus.textContent = words.copied;
      } catch {
        el.copyStatus.textContent = words.copyFailed;
      }
      el.copyStatus.hidden = false;
    });
  }
  function setupFavorite(sourceUrl) {
    if (!window.MetaAdsFavorites || !el.favorite) return;
    const update = (isFavorite) => {
      el.favorite.textContent = isFavorite ? "★" : "☆";
      el.favorite.setAttribute("aria-pressed", String(isFavorite));
      el.favorite.setAttribute("aria-label", isFavorite ? words.removeFavorite : words.addFavorite);
      el.favorite.title = isFavorite ? words.removeFavorite : words.addFavorite;
    };
    update(window.MetaAdsFavorites.contains(sourceUrl));
    window.addEventListener("storage", () => update(window.MetaAdsFavorites.contains(sourceUrl)));
    el.favorite.addEventListener("click", () => update(window.MetaAdsFavorites.toggle(sourceUrl)));
    el.favorite.hidden = false;
  }
  function showError(title, copy) { el.card.hidden = true; el.notice.hidden = true; el.errorTitle.textContent = title; el.errorCopy.textContent = copy; el.error.hidden = false; }

  setupNavigation();
  if (!itemId || itemId.length > 160) { showError(words.invalid, words.invalidCopy); return; }
  try {
    const response = await fetch(`${root}personal-feed.json`, { cache: "no-store" });
    if (!response.ok) throw new Error(`report HTTP ${response.status}`);
    const report = await response.json();
    if (!personalVersions.has(report.schemaVersion)) throw new Error("unsupported report");
    const item = Array.isArray(report.items) ? report.items.find((candidate) => candidate.id === itemId) : null;
    const source = item && Array.isArray(report.sources) ? report.sources.find((candidate) => candidate.id === item.sourceId) : null;
    const sourceUrl = item && safeHttps(item.url);
    if (!item || !source || !sourceUrl) { showError(words.notFound, words.notFoundCopy); return; }
    const result = presentation(item);
    const official = source.classification === "official";
    el.heading.append(make("span", official ? "origin-label origin-label--official" : "origin-label origin-label--unofficial", official ? words.official : words.unofficial), make("p", "source-name", source.name));
    el.title.textContent = result.shortHeadline || item.title;
    el.summary.textContent = result.summary || words.summaryMissing;
    el.status.textContent = result.status === "machine" ? words.statusMachine : result.status === "reviewed" ? words.statusReviewed : words.statusMissing;
    el.status.className = `presentation-status presentation-status--${result.status}`;
    el.original.textContent = item.title;
    appendFact(words.published, item.publishedDate, words.unknown);
    appendFact(words.updated, item.updatedDate, words.unknown);
    if (!item.publishedDate && !item.updatedDate && item.firstObservedAt) appendFact(words.observed, item.firstObservedAt.slice(0, 10), words.unknown);
    const platforms = Array.isArray(item.platformIds) ? item.platformIds.map((id) => platformNames[id] || id).join(" / ") : Array.isArray(item.platforms) ? item.platforms.join(" / ") : null;
    appendFact(words.platform, platforms, words.unclassified);
    el.sourceLink.href = sourceUrl;
    el.sourceLink.textContent = official ? words.sourceOfficial : words.sourceUnofficial;
    if (!official && Array.isArray(item.officialReferences)) {
      const seen = new Set();
      let hasEngineering = false;
      for (const value of item.officialReferences.slice(0, 10)) {
        const label = engineeringReferenceLabel(value);
        const url = label ? value : safeOfficialReference(value);
        if (!url || seen.has(url)) continue;
        seen.add(url);
        if (label) hasEngineering = true;
        const link = make("a", "official-reference-link", label || url);
        if (label) link.lang = "en";
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        const row = make("li");
        row.append(link);
        el.referencesList.append(row);
      }
      if (hasEngineering) {
        el.references.querySelector(".reference-note").textContent = locale === "ja"
          ? "非公式記事で引用された資料です。過去の公式資料も、ニュース一覧とは別に参考リンクとして表示します。"
          : "Resources cited by this unofficial article. Older official resources are shown here separately from the news feed.";
      }
    }
    el.references.hidden = official || !el.referencesList.children.length;
    setupEmailCopy(item, source, sourceUrl, result, official);
    setupFavorite(sourceUrl);
    el.notice.hidden = official;
    if (document.body.classList.contains("reader-embedded")) {
      const heading = document.querySelector("#detail-summary-heading");
      if (result.summary) {
        heading.textContent = el.status.textContent;
        el.status.hidden = true;
      }
      el.card.insertBefore(el.notice, el.original.closest(".detail-section"));
      el.notice.querySelector("span").textContent = locale === "ja"
        ? "非公式の参考情報です。重要な判断の前に公式情報や実環境でご確認ください。"
        : "Unofficial reference. Verify against official information or your own environment before making important decisions.";
      el.heading.querySelector(".source-name").textContent = source.name.replace(/ \(Meta Ads\)$/, "");
      el.copyEmail.textContent = locale === "ja" ? "メール用にコピー" : "Copy for email";
      el.sourceLink.textContent = locale === "ja" ? "原文を開く ↗" : "Open original ↗";
      el.sourceLink.before(el.copyEmail);
      el.facts.replaceChildren();
      if (item.publishedDate) appendFact(words.published, item.publishedDate, words.unknown);
      el.facts.hidden = !item.publishedDate;
    }
    el.card.hidden = false;
    document.title = `${el.title.textContent} | Meta Ads Update Feed`;
  } catch (error) {
    showError(words.error, words.errorCopy);
    console.error(error);
  }
})();
