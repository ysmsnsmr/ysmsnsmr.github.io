(() => {
  const origin = "https://malaysia-seikatsu-news.pages.dev";
  const route = /^\/(news\/malaysia(\/(index(\.html)?|\d{4}-\d{2}-\d{2}(\.html)?)?)?)?$/;
  if (location.origin !== origin || !route.test(location.pathname) ||
      window !== window.top || document.getElementById("news-consent")) return;

  const key = "mynews.analytics.v1";
  const disable = "ga-disable-G-6TKTWZGKXT";
  let started = false;
  let enabled = false;
  function choice() {
    try { return localStorage.getItem(key); } catch { return null; }
  }

  const panel = document.createElement("aside");
  panel.id = "news-consent";
  panel.setAttribute("aria-label", "利用状況の計測");
  panel.innerHTML = `<style>
    #news-consent {background:#fff;border-bottom:1px solid #dae4df;padding:12px 16px;color:#223934;font:14px/1.7 system-ui,sans-serif}
    #news-consent div {max-width:1100px;margin:auto;display:flex;align-items:center;flex-wrap:wrap;gap:8px}
    #news-consent p {flex:1 1 440px;margin:0}
    #news-consent button,#news-settings {font:inherit;color:#00695c;background:#fff;border:1px solid #abc7bf;border-radius:6px;padding:8px 14px;cursor:pointer}
    #news-settings {display:block;margin:16px auto;font-size:14px}
    #news-settings[hidden],#news-consent[hidden] {display:none}
  </style>
  <div><p>ニュースを探しやすくするため、同意した場合のみGoogle アナリティクスでCookieを使い、記事・カテゴリの選択、原文リンクの利用状況、滞在時間、端末情報などをGoogleに送ります。拒否しても閲覧できます。ページ下部で変更できます。
  <a href="https://policies.google.com/technologies/partner-sites?hl=ja" rel="noreferrer" target="_blank">Googleのデータ利用</a>
  <span role="status"></span></p>
  <button type="button">拒否する</button><button type="button">同意する</button></div>`;
  const [deny, allow] = panel.querySelectorAll("button");
  const settings = document.createElement("button");
  settings.id = "news-settings";
  settings.type = "button";
  settings.onclick = () => {
    panel.hidden = false;
    deny.focus();
  };
  document.body.prepend(panel);
  document.body.append(settings);

  function start() {
    if (started) return;
    started = true;
    const layer = window.dataLayer = window.dataLayer || [];
    function gtag() { layer.push(arguments); }
    gtag("consent", "default", {
      analytics_storage: "granted", ad_storage: "denied",
      ad_user_data: "denied", ad_personalization: "denied",
    });
    gtag("set", {
      send_page_view: false, allow_google_signals: false,
      allow_ad_personalization_signals: false, cookie_prefix: "mynews",
      page_location: origin + "/", page_referrer: origin + "/", page_title: "Malaysia News",
    });
    layer.push({"gtm.start": Date.now(), event: "gtm.js"});
    layer.push({event: "news_ready", news_permission: "granted"});
    const script = document.createElement("script");
    script.referrerPolicy = "no-referrer";
    script.async = true;
    script.src = "https://www.googletagmanager.com/gtm.js?id=GTM-KH5X5T9P";
    document.head.append(script);
  }

  function sync() {
    const value = choice();
    enabled = value === "yes";
    window[disable] = !enabled;
    panel.hidden = enabled || value === "no";
    settings.hidden = !panel.hidden;
    settings.textContent = "計測設定：" + (enabled ? "同意中" : "拒否中");
    if (enabled) start();
    else if (started) {
      window.dataLayer?.push({news_permission: "denied"});
      location.reload();
    }
  }
  function choose(value) {
    try { localStorage.setItem(key, value); } catch {
      window[disable] = true;
      enabled = false;
      panel.querySelector("span").textContent = "設定を保存できないため計測しません。";
      return;
    }
    sync();
  }
  deny.onclick = () => choose("no");
  allow.onclick = () => choose("yes");
  window.addEventListener("storage", e => { if (!e.key || e.key === key) sync(); });
  window.addEventListener("pageshow", sync);
  sync();

  const isHome = Boolean(document.querySelector("#edition-stories"));
  const storySections = [...document.querySelectorAll("section[aria-labelledby]")];
  const sectionsByArticle = new Map();
  for (const section of storySections) {
    for (const article of section.querySelectorAll("article.daily-item")) {
      sectionsByArticle.set(article, section.getAttribute("aria-labelledby"));
    }
  }
  const categories = new Map([
    ["category-1", "life"],
    ["category-2", "society_economy"],
    ["disaster-heading", "disaster"],
    ["related-heading", "same_event"],
    ["statement-heading", "politics"],
  ]);
  const events = new Set(["article_select", "source_article_click", "category_select"]);

  function track(event, section) {
    try {
      if (!enabled || choice() !== "yes" || !events.has(event)) return;
      window.dataLayer?.push({
        event,
        page_type: isHome ? "home" : "daily_detail",
        news_category: categories.get(section) ?? (section ? "other" : "all"),
      });
    } catch {
      // No instrumentation failure should interrupt a link or reader action.
    }
  }

  window.trackMalaysiaNews = track;
  function sourceClick(event) {
    if (!enabled || choice() !== "yes") return;
    if (event.type === "auxclick" ? event.button !== 1 : event.button !== 0) return;
    const link = event.target.closest("article.daily-item a.source-link");
    if (!link) return;
    const section = sectionsByArticle.get(link.closest("article.daily-item"));
    const emit = () => track("source_article_click", section);
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey ||
        (link.target && link.target !== "_self") || link.hasAttribute("download")) return emit();
    // Don't hold up navigation. Handle slow or cancelled navigation once too.
    let sent = false;
    function flush() {
      if (sent) return;
      sent = true;
      clearTimeout(timer);
      window.removeEventListener("pagehide", flush, true);
      emit();
    }
    const timer = setTimeout(flush, 800);
    window.addEventListener("pagehide", flush, {capture:true,once:true});
  }
  document.addEventListener("click", sourceClick, true);
  document.addEventListener("auxclick", sourceClick, true);
})();
