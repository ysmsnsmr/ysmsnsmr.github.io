// Run after build_malaysia_cloudflare_pages.py with Playwright installed. No external requests.
const { chromium, devices } = require("playwright");
const assert = require("node:assert/strict"),
  fs = require("node:fs");
const origin = "https://malaysia-seikatsu-news.pages.dev",
  root = require("node:path").resolve(
    process.argv[2] || "cloudflare-malaysia-news-dist",
  );
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.CHROME_BIN,
    args: [
      "--disable-background-networking",
      "--disable-quic",
      "--proxy-server=http://127.0.0.1:1",
    ],
  });
  try {
    for (const d of ["Desktop Chrome", "Pixel 5"]) {
      const ctx = await b.newContext({
        ...devices[d],
        serviceWorkers: "block",
      });
      let tags = 0,
        events = [];
      await ctx.route("**/*", (r) => {
        const u = new URL(r.request().url());
        if (u.hostname === "www.googletagmanager.com") {
          assert.equal(u.search, "?id=GTM-KH5X5T9P");
          tags++;
          return r.fulfill({
            contentType: "text/javascript",
            body: 'const push=dataLayer.push.bind(dataLayer);dataLayer.push=o=>{if(o.event) sessionStorage.mock=JSON.stringify([...JSON.parse(sessionStorage.mock||"[]"),o]);return push(o)}',
          });
        }
        if (
          u.origin === origin ||
          u.hostname === "preview.malaysia-seikatsu-news.pages.dev"
        ) {
          let path = root + u.pathname.replace(/\/$/, "/index.html");
          if (fs.existsSync(path) && fs.statSync(path).isFile())
            return r.fulfill({ path });
        }
        if (r.request().isNavigationRequest())
          return r.fulfill({ contentType: "text/html", body: "Mock source" });
        return r.abort();
      });
      const p = await ctx.newPage();
      p.setDefaultTimeout(60000);
      const btn = (name) =>
        p.getByRole("button", { name, exact: true }).click();
      const cat = (idx) => p.locator(".edition-tabs button").nth(idx).click();
      const row = (idx) => p.locator(".edition-item").nth(idx).click();
      await p.goto(origin + "/?q=privacyprobe");
      await row(1);
      await btn("拒否する");
      await cat(1);
      assert.equal(tags, 0);
      await btn("計測設定：拒否中");
      await btn("同意する");
      await p.waitForFunction(
        () =>
          window.dataLayer?.push !== Array.prototype.push && window.dataLayer,
      );
      await p.waitForLoadState("networkidle");
      assert.equal(tags, 1);
      await cat(0);
      await cat(0);
      await row(1);
      await btn("次へ");
      await btn("前へ");
      await p.locator(".edition-search").fill("privacyprobe");
      await p.locator(".edition-search").fill("");
      if (d === "Pixel 5") await row(1);
      const anchor = p.locator(".edition-body .source-link").first();
      await anchor.evaluate((a) => (a.href = "/mock-source"));
      await anchor.click();
      await p.getByText("Mock source").waitFor();
      events = await p.evaluate(() => JSON.parse(sessionStorage.mock));
      console.log(
        d,
        events.map((o) => o.event),
      );
      assert.equal(
        events.filter((o) => o.event === "category_select").length,
        1,
      );
      assert.equal(
        events.filter((o) => o.event === "article_select").length,
        d === "Pixel 5" ? 4 : 3,
      );
      assert.equal(
        events.filter((o) => o.event === "source_article_click").length,
        1,
      );
      for (const o of events) {
        assert.deepEqual(Object.keys(o).sort(), [
          "event",
          "news_category",
          "page_type",
        ]);
        assert.equal(o.page_type, "home");
        assert.match(
          o.news_category,
          /^(all|life|society_economy|disaster|same_event|politics|other)$/,
        );
      }
      await p.goto(origin + "/news/malaysia/");
      await btn("計測設定：同意中");
      await btn("拒否する");
      await p.waitForLoadState("networkidle");
      await row(1);
      assert.equal(tags, 2);
      assert.equal(await p.evaluate(() => window.dataLayer), undefined);
      await p.goto("https://preview.malaysia-seikatsu-news.pages.dev/");
      assert.equal(await p.locator("#news-consent").count(), 0);
      console.log("PASS consent, rejection, revoke, preview");
      await ctx.close();
    }
  } finally {
    await b.close();
  }
})();
