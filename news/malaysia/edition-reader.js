(() => {
  const stories = document.querySelector("#edition-stories");
  const sections = [...stories.querySelectorAll("section[aria-labelledby]")];
  const mobile = matchMedia("(max-width: 760px)");
  const make = (tag, name, value = "") => {
    const node = document.createElement(tag);
    node.className = name;
    node.textContent = value;
    return node;
  };
  const icon = name => {
    const paths = {
      left: "m15 18-6-6 6-6", right: "m9 18 6-6-6-6", external: "M7 17 17 7M7 7h10v10",
      feedback: "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2zM8 8h8M8 12h6",
    };
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const path = document.createElementNS(svg.namespaceURI, "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    path.setAttribute("d", paths[name]);
    svg.append(path);
    return svg;
  };
  const rows = sections.flatMap((section, category) => {
    const groups = new Map();
    for (const article of section.querySelectorAll("article.daily-item")) {
      const key = article.closest(".related-group") || article;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(article);
    }
    return [...groups].map(([key, articles]) => ({
      category, articles,
      title: key.querySelector("summary")?.firstChild.textContent.trim() ||
        articles[0].querySelector("h3").textContent,
      search: articles.map(article => article.textContent).join(" ").toLowerCase(),
    }));
  });
  if (!rows.length) return;

  const controls = make("div", "edition-controls");
  const query = make("input", "edition-search");
  query.type = "search";
  query.placeholder = "この号の記事を検索";
  query.setAttribute("aria-label", query.placeholder);
  const header = document.querySelector(".page-header");
  const heading = header.querySelector("h1");
  const date = heading.textContent.match(/^(\d+)年(\d+)月(\d+)日 (.*)$/);
  if (date) {
    const [, year, month, day, update] = date;
    const weekday = "日月火水木金土"[new Date(Date.UTC(year, month - 1, day)).getUTCDay()];
    heading.replaceChildren(`${year}年${month}月${day}日`,
      make("small", "edition-weekday", `（${weekday}）`), make("span", "edition-update", update));
  }
  header.classList.add("edition-date");
  header.append(query);
  const tabs = make("nav", "edition-tabs");
  tabs.setAttribute("aria-label", "記事の分類");
  const layout = make("div", "edition-layout");
  const list = make("div", "edition-list");
  const body = make("div", "edition-body");
  body.id = "edition-selection";
  controls.append(tabs);
  layout.append(list, body);
  stories.before(controls, layout);
  layout.after(header.querySelector(".notice"));
  stories.hidden = true;
  document.querySelector(".category-nav").hidden = true;

  let category = -1, active, visible = [];
  const buttons = ["すべて", ...sections.map(section =>
    document.getElementById(section.getAttribute("aria-labelledby")).textContent
  )].map((label, index) => {
    const button = make("button", "", label);
    button.onclick = () => {
      const changed = category !== index - 1;
      category = index - 1;
      render();
      if (changed) track("category_select", sections[category]);
    };
    tabs.append(button);
    return [button, label];
  });
  const source = article => article.querySelector(".source-link, .source-note")?.textContent.replace(/^出典:\s*/, "") || "";
  const sourceNames = new Map(rows.flatMap(row => row.articles.map(article => [article, source(article)])));
  const categoryLabel = row => buttons[row.category + 1][1];
  function track(event, section) {
    try {
      window.trackMalaysiaNews?.(event, section?.getAttribute("aria-labelledby"));
    } catch {
      // Optional analytics must not affect the reader.
    }
  }

  function selectManually(row, focus = false) {
    const changed = row && row !== active;
    select(row, focus);
    if (changed) track("article_select", sections[row.category]);
  }

  function select(row, focus = false) {
    if (active) stories.append(...active.articles);
    active = row;
    body.replaceChildren();
    if (!row) {
      body.hidden = true;
    } else {
      body.hidden = false;
      body.dataset.single = String(row.articles.length === 1);
      body.append(...row.articles);
      for (const article of row.articles) {
        if (article.querySelector(".edition-byline")) continue;
        const byline = make("div", "edition-byline");
        byline.append(make("strong", "edition-tag", categoryLabel(row)), sourceNames.get(article));
        article.prepend(byline);
        const link = article.querySelector(".source-link");
        if (link) {
          const arrow = icon("external");
          arrow.classList.add("edition-arrow");
          link.replaceChildren("原文を読む", arrow);
        }
      }
      const index = visible.indexOf(row);
      const footer = make("div", "edition-pager");
      const prev = make("button", "", "前へ");
      const next = make("button", "", "次へ");
      prev.prepend(icon("left"));
      next.append(icon("right"));
      prev.disabled = index === 0;
      next.disabled = index === visible.length - 1;
      prev.onclick = () => selectManually(visible[index - 1], true);
      next.onclick = () => selectManually(visible[index + 1], true);
      footer.append(prev, make("span", "", `見出し ${index + 1} / ${visible.length}`), next);
      body.append(footer);
      if (mobile.matches) row.button.after(body);
      else layout.append(body);
      if (focus) {
        row.button.focus({ preventScroll: true });
        row.button.scrollIntoView({ block: mobile.matches ? "start" : "nearest" });
      }
    }
    visible.forEach(item => item.button.setAttribute("aria-expanded", String(item === row)));
  }

  function render(preferred) {
    select(null);
    layout.append(body);
    list.replaceChildren();
    const hits = rows.filter(row => row.search.includes(query.value.trim().toLowerCase()));
    buttons.forEach(([button, label], index) => {
      const count = hits.reduce((sum, row) =>
        sum + (index === 0 || row.category === index - 1 ? row.articles.length : 0), 0);
      button.replaceChildren(label, make("span", "edition-count", String(count)));
      button.setAttribute("aria-pressed", String(category === index - 1));
    });
    visible = hits.filter(row => category === -1 || row.category === category);
    for (const row of visible) {
      const button = row.button = make("button", "edition-item");
      const meta = make("span", "edition-meta");
      const byline = row.articles.length > 1 ? `${row.articles.length}記事` :
        sourceNames.get(row.articles[0]).split("（")[0];
      meta.append(make("strong", "edition-tag", categoryLabel(row)), byline);
      button.dataset.category = categoryLabel(row);
      const title = make("span", "edition-item-title");
      title.append(meta, row.title);
      button.append(title, icon("right"));
      button.setAttribute("aria-controls", body.id);
      button.onclick = () => selectManually(active === row && mobile.matches ? null : row);
      list.append(button);
    }
    if (!visible.length) list.append(make("p", "edition-empty", "一致する記事はありません。"));
    select(visible.includes(preferred) ? preferred : visible[0]);
  }

  function reveal(hash) {
    const row = rows.find(item => item.articles.some(article => "#" + article.id === hash));
    if (!row) return;
    if (!visible.includes(row)) {
      category = -1;
      query.value = "";
      render(row);
    } else if (active !== row) select(row);
    requestAnimationFrame(() => document.getElementById(hash.slice(1))?.scrollIntoView());
  }

  query.addEventListener("input", () => render());
  mobile.addEventListener("change", () => select(active));
  window.addEventListener("hashchange", () => reveal(location.hash));
  document.addEventListener("click", event => {
    const hash = event.target.closest('a[href^="#article-"]')?.getAttribute("href");
    if (hash === location.hash) reveal(hash);
  });
  render(rows.find(row => buttons[row.category + 1][1] === "暮らし"));
  reveal(location.hash);

  const nav = document.querySelector(".edition-links");
  if (!nav || !window.HTMLDialogElement) return;
  // News-only Tally ID. Publish reviewed summaries, never raw responses.
  const formId = "LDXB6v";
  const requests = [];
  const statuses = new Map([["review", "検討中"], ["planned", "対応予定"], ["done", "対応済み"]]);
  const open = make("a", "feedback-link");
  open.setAttribute("aria-label", "改善掲示板");
  open.title = "改善掲示板";
  open.append(icon("feedback"), make("span", "", "改善掲示板"));
  open.href = "#feedback";
  open.setAttribute("aria-haspopup", "dialog");
  nav.append(open);
  const board = make("dialog", "news-feedback");
  board.id = "feedback";
  board.setAttribute("aria-labelledby", "feedback-title");
  const title = make("h2", "", "改善掲示板");
  title.id = "feedback-title";
  const close = make("button", "", "閉じる");
  close.onclick = () => board.close();
  const top = make("div", "feedback-top");
  top.append(title, close);
  board.append(top);
  if (/^[A-Za-z0-9]+$/.test(formId)) {
    const send = make("a", "", "要望を送る（Tally）↗");
    send.href = "https://tally.so/r/" + formId;
    send.target = "_blank";
    send.rel = "noopener noreferrer";
    board.append(make("p", "", "個人情報は書かないでください。投稿は自動公開されません。"), send);
  } else {
    board.append(make("p", "", "要望の受付は準備中です。"));
  }
  board.append(make("h3", "", "対応状況"));
  if (!requests.length) board.append(make("p", "", "公開中の要望はまだありません。"));
  for (const { status, summary } of requests) {
    const line = make("p");
    line.append(make("strong", "", statuses.get(status)), "　", summary);
    board.append(line);
  }
  document.body.append(board);
  open.onclick = event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    board.showModal();
  };
  board.onclose = () => {
    if (location.hash === "#feedback") history.replaceState(history.state, "", location.pathname + location.search);
    open.focus({ preventScroll: true });
  };
  if (location.hash === "#feedback") board.showModal();
})();
