(() => {
  "use strict";
  const locale = document.documentElement.lang === "ja" ? "ja" : "en";
  const copy = locale === "ja"
    ? {published: "発表日", updated: "更新日", empty: "該当する資料はありません。", error: "読み込めませんでした。時間をおいて再度お試しください。"}
    : {published: "Published", updated: "Updated", empty: "No matching entries.", error: "Could not load the archive. Please try again later."};
  const endpoint = new URL("./official-archive.json", document.currentScript.src);
  const status = document.getElementById("archive-status");

  function render(list, items) {
    for (const item of items) {
      let url;
      try { url = new URL(item.url); } catch { continue; }
      if (url.protocol !== "https:" || url.username || url.password) continue;
      const row = document.createElement("li");
      const link = document.createElement("a");
      link.href = url.href;
      link.referrerPolicy = "no-referrer";
      link.textContent = item[locale];
      const meta = document.createElement("p");
      meta.textContent = item.source;
      if (item.date) {
        const time = document.createElement("time");
        time.dateTime = item.date;
        time.textContent = item.date;
        meta.append(` · ${copy[item.kind]}: `, time);
      }
      row.append(link, meta);
      list.append(row);
    }
    if (!list.childElementCount) {
      const empty = document.createElement("li");
      empty.textContent = copy.empty;
      list.append(empty);
    }
  }

  fetch(endpoint, { credentials: "same-origin" }).then((response) => {
    if (!response.ok) throw new Error("Archive unavailable");
    return response.json();
  }).then((archive) => {
    const now = new Date();
    const today = now.toISOString().slice(0, 10);
    now.setUTCDate(now.getUTCDate() - 365);
    const cutoff = now.toISOString().slice(0, 10);
    render(document.getElementById("archive-dated"), archive.dated.filter((item) => item.date >= cutoff && item.date <= today));
    render(document.getElementById("archive-help"), archive.undatedHelp);
    status.textContent = "";
  }).catch(() => {
    status.textContent = copy.error;
  });
})();
