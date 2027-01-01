import { createServer } from "node:http";
import { promises as fs } from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const require = createRequire(import.meta.url);
const repositoryRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const fixtureRoot = path.join(repositoryRoot, "scripts/fixtures/meta_ads_tracker");
const fixtureNames = [
  "empty-week",
  "normal-week",
  "high-priority",
  "long-and-unknown-dates",
  "filtered-no-results"
];
const viewports = [
  { name: "mobile", width: 375, height: 667 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "desktop", width: 1440, height: 900 }
];
const fixtures = new Map(
  await Promise.all(
    fixtureNames.map(async (name) => [
      name,
      JSON.parse(await fs.readFile(path.join(fixtureRoot, `${name}.json`), "utf8"))
    ])
  )
);
const demoReport = JSON.parse(await fs.readFile(path.join(repositoryRoot, "meta-ads-updates/demo-latest.json"), "utf8"));
const personalFeedReport = JSON.parse(await fs.readFile(path.join(repositoryRoot, "meta-ads-updates/personal-feed.json"), "utf8"));
const personalFeedV3Report = JSON.parse(await fs.readFile(path.join(repositoryRoot, "scripts/fixtures/meta_ads_personal_feed_v3.json"), "utf8"));
const personalFeedV4Report = JSON.parse(await fs.readFile(path.join(repositoryRoot, "scripts/fixtures/meta_ads_personal_feed_v4.json"), "utf8"));
const engineeringReference = "https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/";
const personalFeedV5Report = {
  ...personalFeedV4Report,
  schemaVersion: "meta-ads-personal-feed/v5",
  sources: [
    ...personalFeedV4Report.sources,
    { id: "meta-business-sdk-releases", name: "Meta Business SDK Releases", classification: "official", sourceUrl: "https://github.com/facebook/facebook-nodejs-business-sdk/releases", contentLanguage: "en", platformIds: ["meta-business-sdk", "marketing-api"] }
  ],
  items: [
    ...personalFeedV4Report.items.map(({ lane, laneEvidence, ...item }) => item),
    {
      ...personalFeedV4Report.items[0],
      id: "meta-business-sdk-releases-cccccccccccccccccccc",
      sourceId: "meta-business-sdk-releases",
      title: "Facebook Node.js Business SDK v27.0.0 released",
      url: "https://github.com/facebook/facebook-nodejs-business-sdk/releases/tag/v27.0.0",
      platformIds: ["meta-business-sdk", "marketing-api"],
      lane: undefined,
      laneEvidence: undefined
    }
  ].map(({ lane, laneEvidence, ...item }) => item.sourceId === "social-media-today-meta-ads"
    ? { ...item, officialReferences: [
        "https://www.facebook.com/business/help/1546753450586085/",
        engineeringReference,
        engineeringReference,
        engineeringReference.replace("fb.com/", "fb.com.example/"),
        engineeringReference.replace("/12/02/", "/02/30/"),
        engineeringReference + "?next=elsewhere",
        engineeringReference.replace("https:", "http:"),
        engineeringReference.replace("fb.com/", "fb.com:443/"),
      ] }
    : item)
};
function presentationV3WithMissingJapaneseSummary(presentation) {
  const locale = (value) => {
    const field = (name) => ({
      status: value.status,
      value: value[name],
      inputHash: value.inputHash,
      generatedAt: value.generatedAt,
      reviewedAt: value.reviewedAt
    });
    return { ...value, fields: { shortHeadline: field("shortHeadline"), summary: field("summary") } };
  };
  const locales = { en: locale(presentation.locales.en), ja: locale(presentation.locales.ja) };
  locales.ja.status = "missing";
  locales.ja.summary = null;
  locales.ja.generatedAt = null;
  locales.ja.fields.summary = { status: "missing", value: null, inputHash: locales.ja.inputHash, generatedAt: null, reviewedAt: null };
  return { ...presentation, schemaVersion: "meta-ads-personal-feed-presentation/v3", locales };
}
const personalFeedV5FieldsReport = {
  ...personalFeedV5Report,
  items: personalFeedV5Report.items.map((item) => ({
    ...item,
    presentation: presentationV3WithMissingJapaneseSummary(item.presentation)
  }))
};
const axeSource = await fs.readFile(require.resolve("axe-core/axe.min.js"), "utf8");
const artifactDirectory = process.env.META_ADS_UI_ARTIFACT_DIR
  ? path.resolve(process.env.META_ADS_UI_ARTIFACT_DIR)
  : null;
if (artifactDirectory) await fs.mkdir(artifactDirectory, { recursive: true });

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function isInside(root, candidate) {
  return candidate === root || candidate.startsWith(`${root}${path.sep}`);
}

function reportFor(fixture) {
  return {
    schemaVersion: "meta-ads-weekly-index/v1",
    generatedAt: "2026-08-21T10:00:00Z",
    week: fixture.week,
    filters: fixture.filters,
    items: fixture.items
  };
}

function delayedRecoveryReportFor(fixture) {
  return {
    ...reportFor(fixture),
    schemaVersion: "meta-ads-weekly-index/v2",
    publication: {
      mode: "delayed_recovery",
      label: "遅延回復データ",
      recoveryHash: "a".repeat(64),
      recoveryGeneratedAt: "2026-08-29T03:03:02Z",
      cutoffAt: "2026-08-28T09:00:00Z",
      missingPreCutoffDates: ["2026-08-28"]
    }
  };
}

function personalFeedFixture() {
  const sources = [
    { id: "meta-product-news-rss", name: "Meta Newsroom Product News", classification: "official", sourceUrl: "https://about.fb.com/news/category/product-news/", platforms: ["Metaプラットフォーム全般"] },
    { id: "search-engine-land-meta-rss", name: "Search Engine Land (Meta / PPC)", classification: "unofficial", sourceUrl: "https://searchengineland.com/library/platforms/meta", platforms: ["Meta Ads"] }
  ];
  return {
    schemaVersion: "meta-ads-personal-feed/v2",
    generatedAt: "2026-08-29T09:00:00Z",
    sources,
    items: [
      { id: "meta-product-news-rss-aaaaaaaaaaaaaaaaaaaa", sourceId: "meta-product-news-rss", title: "Meta公式の製品更新", url: "https://about.fb.com/news/2026/08/product-update/", publishedDate: "2026-08-29", updatedDate: null, firstObservedAt: "2026-08-29T09:00:00Z", lastObservedAt: "2026-08-29T09:00:00Z", platforms: ["Metaプラットフォーム全般"], matchEvidence: [], presentation: { schemaVersion: "meta-ads-personal-feed-presentation/v1", status: "generated", shortHeadlineJa: "Meta公式の製品更新", summaryJa: "Metaの製品更新に関するお知らせです。", sourceFingerprint: "a".repeat(64), generatedAt: "2026-08-29T09:00:00Z" } },
      { id: "search-engine-land-meta-rss-bbbbbbbbbbbbbbbbbbbb", sourceId: "search-engine-land-meta-rss", title: "Meta Ads APIの観測記事", url: "https://searchengineland.com/meta-ads-api/", publishedDate: "2026-08-28", updatedDate: "2026-08-29", firstObservedAt: "2026-08-29T09:00:00Z", lastObservedAt: "2026-08-29T09:00:00Z", platforms: ["Meta Ads"], matchEvidence: ["category:PPC"], presentation: { schemaVersion: "meta-ads-personal-feed-presentation/v1", status: "generated", shortHeadlineJa: "Meta Ads APIの観測", summaryJa: "Meta Ads APIに関する観測記事です。", sourceFingerprint: "b".repeat(64), generatedAt: "2026-08-29T09:00:00Z" } },
      { id: "search-engine-land-meta-rss-cccccccccccccccccccc", sourceId: "search-engine-land-meta-rss", title: "Meta Adsの表示変更", url: "https://searchengineland.com/meta-ads-ui/", publishedDate: null, updatedDate: null, firstObservedAt: "2026-08-29T09:00:00Z", lastObservedAt: "2026-08-29T09:00:00Z", platforms: ["Meta Ads"], matchEvidence: ["category:PPC"], presentation: { schemaVersion: "meta-ads-personal-feed-presentation/v1", status: "pending", shortHeadlineJa: null, summaryJa: null, sourceFingerprint: "c".repeat(64), generatedAt: null } }
    ]
  };
}

async function startServer() {
  const server = createServer(async (request, response) => {
    try {
      const url = new URL(request.url || "/", "http://127.0.0.1");
      if (url.pathname === "/meta-ads-updates/latest.json") {
        const referer = new URL(request.headers.referer || "http://127.0.0.1/");
        const fixtureName = referer.searchParams.get("fixture");
        if (fixtureName) {
          if (fixtureName === "delayed-recovery") {
            response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
            return response.end(JSON.stringify(delayedRecoveryReportFor(fixtures.get("normal-week"))));
          }
          const fixture = fixtures.get(fixtureName);
          if (!fixture) return response.writeHead(404).end("Unknown fixture");
          response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
          return response.end(JSON.stringify(reportFor(fixture)));
        }
      }
      if (url.pathname === "/meta-ads-updates/personal-feed.json") {
        const referer = new URL(request.headers.referer || "http://127.0.0.1/");
        if (referer.searchParams.get("personal-fixture") === "1") {
          response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
          return response.end(JSON.stringify(personalFeedFixture()));
        }
        if (referer.searchParams.get("personal-fixture") === "v3") {
          response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
          return response.end(JSON.stringify(personalFeedV3Report));
        }
        if (referer.searchParams.get("personal-fixture") === "v4") {
          response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
          return response.end(JSON.stringify(personalFeedV4Report));
        }
        if (referer.searchParams.get("personal-fixture") === "v5") {
          response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
          return response.end(JSON.stringify(personalFeedV5Report));
        }
        if (referer.searchParams.get("personal-fixture") === "fields") {
          response.writeHead(200, { "content-type": "application/json; charset=utf-8" });
          return response.end(JSON.stringify(personalFeedV5FieldsReport));
        }
      }
      let filePath = path.resolve(repositoryRoot, `.${decodeURIComponent(url.pathname)}`);
      if (!isInside(repositoryRoot, filePath)) return response.writeHead(403).end("Forbidden");
      const stat = await fs.stat(filePath).catch(() => null);
      if (stat?.isDirectory()) filePath = path.join(filePath, "index.html");
      const mime = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml" }[path.extname(filePath)] || "application/octet-stream";
      response.writeHead(200, { "content-type": `${mime}; charset=utf-8` });
      response.end(await fs.readFile(filePath));
    } catch {
      response.writeHead(404).end("Not found");
    }
  });
  await new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  assert(address && typeof address !== "string", "Could not start UI test server");
  return {
    origin: `http://127.0.0.1:${address.port}`,
    close: () => new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()))
  };
}

async function applyFixtureFilters(page, fixture) {
  if (fixture.filters.query) await page.fill("#query-filter", fixture.filters.query);
}

async function assertTokens(page) {
  const values = await page.evaluate(() => {
    const root = getComputedStyle(document.documentElement);
    const masthead = getComputedStyle(document.querySelector(".masthead"));
    const panel = getComputedStyle(document.querySelector(".control-panel"));
    return {
      canvas: root.getPropertyValue("--tracker-canvas").trim(),
      blue: root.getPropertyValue("--tracker-blue").trim(),
      radius: root.getPropertyValue("--tracker-radius-md").trim(),
      target: root.getPropertyValue("--tracker-target-min").trim(),
      mastheadDisplay: masthead.display,
      mastheadBorder: masthead.borderBottomStyle,
      panelRadius: panel.borderRadius
    };
  });
  assert(JSON.stringify(values) === JSON.stringify({
    canvas: "#f5f7fb",
    blue: "#1967d2",
    radius: "10px",
    target: "44px",
    mastheadDisplay: "grid",
    mastheadBorder: "solid",
    panelRadius: "0px"
  }), `Approved Workbench token/layout mismatch: ${JSON.stringify(values)}`);
}

async function assertAccessibilityAndLayout(page, label) {
  assert(await page.locator(".masthead-copy").count() === 0, `${label}: redundant masthead description must not be shown`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert(overflow <= 1, `${label}: horizontal overflow ${overflow}px`);
  const undersized = await page.locator("button, select, input, .source-link, .detail-link, .update-title-link, .sdk-update-log-link, .back-link, .locale-switch a").evaluateAll((nodes) =>
    nodes.map((node) => ({ text: node.textContent || node.getAttribute("placeholder"), rect: node.getBoundingClientRect() }))
      .filter(({ rect }) => rect.width > 0 && rect.height > 0 && (rect.height < 44 || rect.width < 44))
      .map(({ text, rect }) => `${text}:${rect.width}x${rect.height}`)
  );
  assert(undersized.length === 0, `${label}: controls below 44px: ${undersized.join(", ")}`);
  await page.locator("body").click({ position: { x: 1, y: 1 } });
  await page.keyboard.press("Tab");
  const focus = await page.evaluate(() => {
    const active = document.activeElement;
    const style = getComputedStyle(active);
    return { id: active?.id, outline: style.outlineStyle, width: style.outlineWidth };
  });
  assert(["locale-en", "query-filter"].includes(focus.id) && focus.outline !== "none" && focus.width === "3px", `${label}: keyboard focus is not visibly styled`);
  await page.addScriptTag({ content: axeSource });
  const axe = await page.evaluate(async () => globalThis.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] }));
  assert(axe.violations.length === 0, `${label}: axe violations: ${axe.violations.map((item) => item.id).join(", ")}`);
}

async function assertDetailAccessibilityAndLayout(page, label) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert(overflow <= 1, `${label}: horizontal overflow ${overflow}px`);
  const undersized = await page.locator(".source-link, .back-link, .copy-email-button, .favorite-button, .locale-switch a").evaluateAll((nodes) =>
    nodes.map((node) => ({ text: node.textContent, rect: node.getBoundingClientRect() }))
      .filter(({ rect }) => rect.width > 0 && rect.height > 0 && (rect.height < 44 || rect.width < 44))
      .map(({ text, rect }) => `${text}:${rect.width}x${rect.height}`)
  );
  assert(undersized.length === 0, `${label}: controls below 44px: ${undersized.join(", ")}`);
  await page.locator("body").click({ position: { x: 1, y: 1 } });
  await page.keyboard.press("Tab");
  const focus = await page.evaluate(() => {
    const active = document.activeElement;
    const style = getComputedStyle(active);
    return { id: active?.id, outline: style.outlineStyle, width: style.outlineWidth };
  });
  assert(focus.id === "back-link" && focus.outline !== "none" && focus.width === "3px", `${label}: keyboard focus is not visibly styled`);
  await page.addScriptTag({ content: axeSource });
  const axe = await page.evaluate(async () => globalThis.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] }));
  assert(axe.violations.length === 0, `${label}: axe violations: ${axe.violations.map((item) => item.id).join(", ")}`);
}

const server = await startServer();
const browser = await chromium.launch({ headless: true });
let caseCount = 0;
try {
  for (const width of [375, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 800 }, hasTouch: width === 375 });
    await page.goto(server.origin + "/meta-ads-updates/ja/", { waitUntil: "networkidle" });
    assert(await page.locator('a[href*="official-archive"]').count() === 0, "no separate archive");
    if (width === 1440) await page.locator(".reader-tabs button").nth(1).press("Enter");
    const entry = page.locator("#official-list .update-title-link").first();
    if (width === 375) await entry.tap();
    else await entry.press("Enter");
    const detail = width === 375 ? page : page.frameLocator(".reader-frame");
    await detail.locator("#detail-title").waitFor();
    assert(await detail.locator("#detail-source-link").isVisible(), "official source visible");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "no overflow");
    await page.close();
  }
  for (const width of [375, 1360]) {
    const page = await browser.newPage({ viewport: { width, height: 800 }, hasTouch: width === 375 });
    const tallyRequests = [];
    await page.context().route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.hostname === "tally.so") tallyRequests.push({ url: url.href, referer: route.request().headers().referer });
      return url.origin === server.origin ? route.continue() : route.abort();
    });
    await page.goto(server.origin + "/meta-ads-updates/ja/?q=Meta", { waitUntil: "networkidle" });
    const trigger = page.locator('a[href="#feedback"]');
    if (width === 375) await trigger.tap();
    else await trigger.press("Enter");
    await page.locator("#feedback[open]").waitFor({ timeout: 3000 });
    for (const request of ["よく使うタグを保存したい", "Engineering at Meta"]) {
      const row = page.locator("#feedback p").filter({ hasText: request });
      assert(await row.locator("strong").textContent() === "対応済み", request);
    }
    const intake = page.locator("#feedback a");
    assert(await intake.getAttribute("href") === "https://tally.so/r/RWRZzK", "use the published respondent URL without parameters");
    assert(await intake.getAttribute("referrerpolicy") === "no-referrer", "do not send the feed URL");
    assert(await intake.getAttribute("rel") === "noopener noreferrer", "isolate the external tab");
    assert(!await page.locator("#feedback form, #feedback iframe").count(), "intake must stay external");
    assert(tallyRequests.length === 0, "opening the board must not contact Tally");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "feedback overflow");
    if (artifactDirectory) await page.screenshot({ path: path.join(artifactDirectory, "board-" + width + ".png") });
    if (width === 375) await page.locator("#feedback button").tap();
    else await page.keyboard.press("Escape");
    await page.waitForFunction(() => !location.hash && document.activeElement.matches('a[href="#feedback"]'));
    assert(page.url().endsWith("?q=Meta"), "feedback preserves search");
    await page.goto(server.origin + "/meta-ads-updates/#feedback");
    assert(await page.getByRole("dialog", { name: "Feedback" }).isVisible(), "direct English feedback link");
    assert(await page.locator("#feedback p").filter({ hasText: "Engineering at Meta" }).locator("strong").textContent() === "Done", "English engineering status");
    await page.goto(server.origin + "/meta-ads-updates/ja/?q=Meta#feedback");
    const [request] = await Promise.all([
      page.context().waitForEvent("request", { predicate: candidate => new URL(candidate.url()).hostname === "tally.so", timeout: 5000 }),
      intake.click(),
    ]);
    assert(request.url() === "https://tally.so/r/RWRZzK" && !(await request.headerValue("referer")), "outgoing link must not pass search or referrer");
    await page.close();
  }
  for (const fixtureName of fixtureNames) {
    const fixture = fixtures.get(fixtureName);
    for (const viewport of viewports) {
      const page = await browser.newPage({ viewport: { width: viewport.width, height: viewport.height } });
      const consoleErrors = [];
      const pageErrors = [];
      page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
      page.on("pageerror", (error) => pageErrors.push(error.message));
      const label = `${fixtureName}/${viewport.name}`;
      await page.goto(`${server.origin}/meta-ads-updates/index.html?fixture=${fixtureName}`, { waitUntil: "networkidle" });
      await applyFixtureFilters(page, fixture);
      const expectedCount = fixtureName === "filtered-no-results" ? 0 : fixture.items.length;
      assert(await page.locator("#update-list .update-card").count() === expectedCount, `${label}: unexpected card count`);
      if (expectedCount === 0) assert(await page.locator("#empty-state").isVisible(), `${label}: empty state is missing`);
      assert(consoleErrors.length === 0 && pageErrors.length === 0, `${label}: runtime errors: ${[...consoleErrors, ...pageErrors].join("; ")}`);
      await assertTokens(page);
      await assertAccessibilityAndLayout(page, label);
      if (artifactDirectory) {
        await page.screenshot({ path: path.join(artifactDirectory, `${fixtureName}-${viewport.name}-viewport.png`) });
        await page.screenshot({ path: path.join(artifactDirectory, `${fixtureName}-${viewport.name}-full-page.png`), fullPage: true });
      }
      await page.close();
      caseCount += 1;
    }
  }

  const productionPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const productionConsoleErrors = [];
  const productionPageErrors = [];
  productionPage.on("console", (message) => { if (message.type() === "error") productionConsoleErrors.push(message.text()); });
  productionPage.on("pageerror", (error) => productionPageErrors.push(error.message));
  await productionPage.goto(`${server.origin}/meta-ads-updates/index.html`, { waitUntil: "networkidle" });
  const multilingualPage = await browser.newPage();
  for (const [lang, placeholder, official, note] of [
    ["zh-Hans", "搜索标题和摘要", "Meta 官方更新", "文章详情以英文显示。"],
    ["es", "Buscar en titulares y resúmenes", "Novedades oficiales de Meta", "Los detalles del artículo se muestran en inglés."],
    ["ko", "제목 및 요약 검색", "Meta 공식 업데이트", "기사 상세 내용은 영어로 표시됩니다."],
  ]) {
    await multilingualPage.setViewportSize({ width: 1360, height: 900 });
    await multilingualPage.goto(`${server.origin}/meta-ads-updates/?lang=${lang}`);
    assert(await multilingualPage.locator("html").getAttribute("lang") === lang, `Document language: ${lang}`);
    assert(await multilingualPage.locator("#query-filter").getAttribute("placeholder") === placeholder, `Search copy: ${lang}`);
    assert(await multilingualPage.locator("#official-group-heading").textContent() === official, `Section copy: ${lang}`);
    const notice = multilingualPage.locator(".reader-language-note");
    await notice.waitFor();
    assert(await notice.textContent() === note, `English detail notice: ${lang}`);
    const headline = multilingualPage.locator(".update-title-link").first();
    await headline.click();
    const frame = multilingualPage.frameLocator(".reader-frame");
    await frame.locator("#detail-title").waitFor();
    assert(await frame.locator("html").getAttribute("lang") === "en", `English detail pane: ${lang}`);
    assert(new URL(multilingualPage.url()).searchParams.get("lang") === lang, `Desktop stays on translated feed: ${lang}`);
    await multilingualPage.setViewportSize({ width: 375, height: 800 });
    assert(await notice.isVisible(), `Mobile English detail notice: ${lang}`);
    await headline.click();
    await multilingualPage.waitForURL(/\/detail\.html\?/);
    assert(await multilingualPage.locator("html").getAttribute("lang") === "en", `Mobile English detail: ${lang}`);
    assert(new URL(multilingualPage.url()).searchParams.get("fromLang") === lang, `Mobile detail keeps origin: ${lang}`);
    await multilingualPage.locator("#back-link").click();
    await multilingualPage.waitForURL((url) => url.searchParams.get("lang") === lang);
    assert(await multilingualPage.locator("html").getAttribute("lang") === lang, `Mobile returns to original language: ${lang}`);
  }
  await multilingualPage.close();
  const olderItems = personalFeedReport.items.slice(100).filter((item) => item.sourceId !== "meta-business-sdk-releases");
  if (olderItems.length) {
    const overlay = JSON.parse(await fs.readFile(path.join(repositoryRoot, "meta-ads-updates/headline-translations.json"), "utf8"));
    const mobile = await browser.newPage({ viewport: { width: 375, height: 800 }, hasTouch: true });
    for (const lang of ["zh-Hans", "es", "ko"]) {
      await mobile.goto(`${server.origin}/meta-ads-updates/?lang=${lang}`, { waitUntil: "networkidle" });
      const links = mobile.locator(".update-title-link");
      await links.first().waitFor();
      assert(await links.count() === personalFeedReport.items.filter((item) => item.sourceId !== "meta-business-sdk-releases").length, `Mobile expanded list: ${lang}`);
      assert(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `Expanded list overflows: ${lang}`);
      const { id, tag } = await mobile.evaluate(({ items, translated, lang }) => {
        for (const item of items) {
          if (translated[item.id]?.[lang]?.status !== "machine") continue;
          const tag = [...document.querySelectorAll("#featured-tags [data-tag-id]")]
            .map((element) => element.dataset.tagId).find((value) => window.MetaAdsTags.matches(item, value));
          if (tag) return { id: item.id, tag };
        }
        return {};
      }, { items: olderItems, translated: overlay.items, lang });
      assert(id && tag, `Need an older article with a translated title and featured tag: ${lang}`);
      const target = mobile.locator(`.update-title-link[href*="id=${id}"]`);
      const title = overlay.items[id][lang].value;
      assert(await target.getAttribute("lang") === lang && await target.textContent() === title, `Older translated headline: ${lang}`);
      const olderSdk = personalFeedReport.items.slice(100).find((item) =>
        item.sourceId === "meta-business-sdk-releases" && overlay.items[item.id]?.[lang]?.status === "machine");
      if (olderSdk) {
        const versions = mobile.locator(`.sdk-update-log-version[lang="${lang}"]`);
        assert((await versions.allTextContents()).includes(overlay.items[olderSdk.id][lang].value), `Older SDK log headline: ${lang}`);
      }
      const search = mobile.locator("#query-filter");
      await search.fill(title);
      assert(await target.isVisible(), `An older article should be found by its translated headline: ${lang}`);
      assert(await links.count() < personalFeedReport.items.length / 2, `Search must narrow the list: ${lang}`);
      await search.fill("");
      await mobile.locator(`#featured-tags [data-tag-id="${tag}"]`).tap();
      assert(await mobile.locator(`#featured-tags [data-tag-id="${tag}"]`).getAttribute("aria-current") === "true", `Tag selected on mobile: ${lang}`);
      assert(await target.isVisible() && await links.count() < personalFeedReport.items.length - 10, `Tag finds older articles and filters results: ${lang}`);
      assert(new URL(mobile.url()).searchParams.get("lang") === lang, `Tag selection keeps language: ${lang}`);
      if (artifactDirectory) {
        await mobile.screenshot({ path: path.join(artifactDirectory, `expanded-feed-mobile-${lang}.png`) });
      }
    }
    await mobile.close();
  }
  const productionCards = await productionPage.locator(".update-card").count();
  const productionRegularItems = personalFeedReport.items.filter((item) => item.sourceId !== "meta-business-sdk-releases").length;
  const productionSdkItems = personalFeedReport.items.filter((item) => item.sourceId === "meta-business-sdk-releases").length;
  assert(productionCards === productionRegularItems, `production route did not read regular personal-feed items: ${[...productionConsoleErrors, ...productionPageErrors].join("; ")}`);
  const publicationDates = await productionPage.locator(".update-card").evaluateAll((cards) => cards.map((card) => {
    const link = card.querySelector(".update-title-link");
    const date = card.querySelector(".reader-row-meta time");
    return [new URL(link.href).searchParams.get("id"), date?.dateTime ?? null, date?.textContent ?? null];
  }));
  const datesById = new Map(personalFeedReport.items.map((item) => [item.id, item.publishedDate || null]));
  assert(publicationDates.every(([id, date, text]) => datesById.get(id) === date && date === text), "reader metadata must show the publication date only, without a date fallback");
  assert(await productionPage.locator("#sdk-list .sdk-update-log-item").count() === productionSdkItems, "production route did not render SDK releases in the update log");
  assert(productionSdkItems === 0 && !await productionPage.locator("#sdk-group").isVisible(),
    "SDK releases must not be published or show an empty log in the ordinary production feed");
  assert(await productionPage.locator("#sdk-list .update-card").count() === 0, "SDK releases must not use ordinary news cards");
  assert(await productionPage.locator(".lane-label").count() === 0, "production route must not expose ACTION or WATCH labels");
  assert(!(await productionPage.locator("#demo-banner").isVisible()), "production route must not show the demo banner");
  assert(!(await productionPage.locator("#recovery-banner").isVisible()), "ordinary production route must not show the delayed-recovery banner");
  assert(await productionPage.locator("#unofficial-notice").isVisible(), "Personal Feed must show the non-official-source notice");
  assert(await productionPage.evaluate(() => {
    const group = document.querySelector("#unofficial-group");
    const notice = document.querySelector("#unofficial-notice");
    const heading = document.querySelector("#unofficial-group-heading");
    const list = document.querySelector("#unofficial-list");
    const count = document.querySelector("#result-summary");
    return group.contains(notice) && !!(heading.compareDocumentPosition(notice) & Node.DOCUMENT_POSITION_FOLLOWING) &&
      !!(notice.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING) &&
      getComputedStyle(count).position === "absolute" && getComputedStyle(count).clip !== "auto";
  }), "Unofficial notice must precede its list, and result count must be visually hidden");
  assert(await productionPage.evaluate(() => {
    const header = document.querySelector(".masthead");
    const filters = document.querySelector(".control-panel");
    const notice = document.querySelector("#unofficial-notice");
    return !!(header.compareDocumentPosition(filters) & Node.DOCUMENT_POSITION_FOLLOWING) &&
      !!(filters.compareDocumentPosition(notice) & Node.DOCUMENT_POSITION_FOLLOWING) &&
      header.querySelector("#week-stamp") !== null;
  }), "Header, filters, and notice must appear in the intended order");
  assert((await productionPage.locator("#week-stamp").textContent()).includes("MYT"), "retrieval timestamp must identify Malaysia time");
  const unofficialNotice = await productionPage.locator("#unofficial-notice").textContent();
  assert(unofficialNotice.includes("do not represent Meta’s official position") && unofficialNotice.includes("cross-check with additional sources"), "English Personal Feed notice must explain how unofficial information is handled");
  assert(!unofficialNotice.includes("must be confirmed by Meta"), "Personal Feed must not imply that every unofficial item has an official counterpart");
  await productionPage.close();

  const tagPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await tagPage.goto(`${server.origin}/meta-ads-updates/ja/`, { waitUntil: "networkidle" });
  assert(await tagPage.locator(".masthead .locale-switch").isVisible(), "language switching must be visible in the header");
  assert(await tagPage.locator("#featured-tags .tag-chip--all").isVisible(), "all tags must be visible beside the featured tags");
  assert(await tagPage.locator('.reader-open, a[href="#top"]').count() === 0, "redundant desktop links must not be rendered");
  assert(await tagPage.locator(".tracker-shell").evaluate((shell) => Math.abs(shell.getBoundingClientRect().width - Math.min(1320, document.documentElement.clientWidth * .94)) <= 1), "desktop reader must use the reference shell width");
  assert((await tagPage.locator(".reader-tabs button").allTextContents()).join("|") === "すべて|Meta公式|非公式|★ 保存", "desktop reader must expose the approved four tabs");
  await tagPage.locator(".reader-tabs button").nth(3).click();
  assert(await tagPage.locator(".reader-no-rows").isVisible(), "empty saved tab must provide feedback");
  await tagPage.locator(".reader-tabs button").first().click();
  assert((await tagPage.locator(".tag-hint").textContent()).includes("記事の主題とは限りません"), "home tag guidance must describe mentions");
  const homeTags = await tagPage.evaluate(() => ({
    expected: ["AI", "キャンペーン", "クリエイティブ", "配置", "オーディエンス"],
    shown: [...document.querySelectorAll("#featured-tags .tag-chip:not(.tag-chip--all)")].map((link) => link.textContent),
    ids: window.MetaAdsTags.tags.map((tag) => tag.id),
  }));
  assert(JSON.stringify(homeTags.shown) === JSON.stringify(homeTags.expected), "home must display the five selected tags in order");
  assert(homeTags.shown.includes("配置") && !homeTags.shown.includes("広告配置"), "placement tag must use the requested Japanese label");
  assert(["meta-pixel", "conversions-api", "advantage-plus"].every((id) => !homeTags.ids.includes(id)), "removed tags must not remain in the catalog");
  await tagPage.setViewportSize({ width: 375, height: 667 });
  assert(await tagPage.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth <= 1), "all home tags must not overflow on mobile");
  assert(await tagPage.locator("#featured-tags .tag-chip:not(.tag-chip--all)").count() === homeTags.expected.length, "all home tags must remain available on mobile");
  await tagPage.setViewportSize({ width: 1440, height: 900 });
  assert(await tagPage.evaluate(() => {
    const hit = (title, id) => window.MetaAdsTags.matches({title}, id);
    return hit("Lead ads", "lead-generation") && !hit("This leads to results", "lead-generation")
      && hit("Reels", "reels") && hit("入札", "bidding") && hit("Ads ranking", "ads-ranking")
      && hit("Andromeda", "andromeda") && hit("GEM", "gem") && !hit("Engagement", "gem");
  }), "advertising and engineering tag boundaries");
  const summaryMatches = await tagPage.evaluate(() => {
    const matches = (presentation) => window.MetaAdsTags.matches({ title: "General update", presentation }, "meta-muse");
    return {
      enOnly: matches({ schemaVersion: "meta-ads-personal-feed-presentation/v3", locales: { en: { status: "missing", fields: { summary: { status: "machine", value: "Muse is mentioned." } } } } }),
      jaOnly: matches({ schemaVersion: "meta-ads-personal-feed-presentation/v3", locales: { ja: { status: "missing", fields: { summary: { status: "reviewed", value: "Museについての説明。" } } } } }),
      missing: matches({ schemaVersion: "meta-ads-personal-feed-presentation/v3", locales: { en: { status: "missing", fields: { summary: { status: "missing", value: "Muse" } } } } }),
      v2: matches({ schemaVersion: "meta-ads-personal-feed-presentation/v2", locales: { en: { status: "reviewed", summary: "Muse is mentioned." } } }),
      v1: matches({ status: "generated", summaryJa: "Museに言及。" }),
      v1Pending: matches({ status: "pending", summaryJa: "Museに言及。" }),
    };
  });
  assert(summaryMatches.enOnly && summaryMatches.jaOnly && summaryMatches.v2 && summaryMatches.v1 && !summaryMatches.missing && !summaryMatches.v1Pending, "summary tags must honor field and locale status");
  const topicMatches = await tagPage.evaluate(() => {
    const matches = (id, text) => window.MetaAdsTags.matches({ title: text }, id);
    return {
      budget: matches("budget", "Budgets and 予算"),
      campaign: matches("campaign", "Campaigns and キャンペーン"),
      ai: matches("ai", "AI and artificial intelligence"),
      exclusion: matches("exclusion", "Excluding audiences and 除外"),
      summary: window.MetaAdsTags.matches({ title: "Update", presentation: { schemaVersion: "meta-ads-personal-feed-presentation/v3", locales: { ja: { fields: { summary: { status: "machine", value: "予算の変更" } } } } } }, "budget"),
      unrelatedAi: matches("ai", "Campaign details and email"),
      unrelatedBudget: matches("budget", "Budgetary constraints"),
      unrelatedExclude: matches("exclusion", "Exclusive feature"),
    };
  });
  assert(await tagPage.evaluate(() => [
    ["attribution", "Custom Attribution Setup", "アトリビューション設定", "attributions"],
    ["partnership-ads", "Branded Content Ads", "パートナーシップ広告の設定", "Business partnership"],
    ["mcp", "Meta Ads MCP Servers", "Model Context Protocol", "MCPX"],
  ].every(([id, first, second, unrelated]) => {
    const matches = (title) => window.MetaAdsTags.matches({ title }, id);
    return matches(first) && matches(second) && !matches(unrelated);
  })), "new topic tags must match specific mentions and reject near misses");
  assert(topicMatches.budget && topicMatches.campaign && topicMatches.ai && topicMatches.exclusion && topicMatches.summary && !topicMatches.unrelatedAi && !topicMatches.unrelatedBudget && !topicMatches.unrelatedExclude, "topic tags must match supported terms without partial-word false positives");
  await tagPage.getByRole("link", { name: "すべてのタグ" }).click();
  await tagPage.getByRole("link", { name: /^Meta One\s*\d+件$/ }).click();
  await tagPage.locator('.tag-chip[aria-current="true"]').waitFor({ state: "visible" });
  assert(new URL(tagPage.url()).searchParams.get("tag") === "meta-one", "featured tag must update the URL");
  assert(await tagPage.locator(".update-card").count() > 0, "Meta One tag must show matching updates");
  assert(await tagPage.evaluate(() => !window.MetaAdsTags.matches({ title: "Unrelated update" }, "meta-one")), "unrelated articles must not match Meta One");
  assert((await tagPage.locator("#locale-en").getAttribute("href")).includes("tag=meta-one"), "language switch must retain the selected tag");
  await tagPage.locator(".update-title-link").first().click();
  await tagPage.frameLocator(".reader-frame").locator("#detail-source-link").waitFor({ state: "visible" });
  const readerTitle = tagPage.frameLocator(".reader-frame").locator("#detail-title");
  assert(await readerTitle.evaluate((title) => {
    const pixels = parseFloat(getComputedStyle(title).fontSize);
    const expected = Math.max(24, Math.min(32, window.innerWidth * .03843));
    return Math.abs(pixels - expected) < .2;
  }), "reader heading must scale with the embedded reading width");
  assert(new URL(tagPage.url()).searchParams.get("tag") === "meta-one", "desktop reader must keep the tagged list open");
  await tagPage.setViewportSize({ width: 375, height: 667 });
  await tagPage.locator(".update-title-link").first().click();
  assert((await tagPage.locator("#back-link").getAttribute("href")).includes("tag=meta-one"), "detail return must retain the selected tag");
  await tagPage.locator("#back-link").click();
  await tagPage.getByRole("link", { name: "すべてのタグ" }).click();
  assert((await tagPage.locator("h1").textContent()).includes("タグから記事を探す"), "tag directory must be reachable");
  await tagPage.getByRole("link", { name: /広告マネージャー/ }).waitFor({ state: "visible" });
  assert((await tagPage.locator("#tags-list").textContent()).includes("広告マネージャー"), "tag directory must include all catalog tags");
  for (const label of ["予算", "キャンペーン", "AI", "除外"]) {
    assert(await tagPage.getByRole("link", { name: new RegExp(`^${label} *[0-9]+件$`) }).count() === 1, `tag directory must include ${label}`);
  }
  await tagPage.setViewportSize({ width: 375, height: 667 });
  assert(await tagPage.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth <= 1), "tag directory must not overflow on mobile");
  await tagPage.addScriptTag({ content: axeSource });
  const tagAxe = await tagPage.evaluate(async () => globalThis.axe.run(document, { runOnly: ["wcag2a", "wcag2aa"] }));
  assert(tagAxe.violations.length === 0, `tag directory accessibility violations: ${tagAxe.violations.map((item) => item.id).join(", ")}`);
  await tagPage.getByRole("link", { name: /広告マネージャー/ }).click();
  assert(new URL(tagPage.url()).searchParams.get("tag") === "ads-manager", "directory tag must filter the list");
  await tagPage.locator('.tag-chip[aria-current="true"]').waitFor({ state: "visible" });
  assert(await tagPage.locator('.tag-chip[aria-current="true"]').count() === 1, "selected tag must remain visible");
  await tagPage.locator('.tag-chip[aria-current="true"]').click();
  assert(!new URL(tagPage.url()).searchParams.has("tag"), "clicking the active tag must clear it");
  await tagPage.locator(".tag-chip--all").click();
  const pin = tagPage.locator(".pin").first();
  await pin.press("Enter");
  assert(await tagPage.locator("#chosen button").count() === 5 && await tagPage.locator("#hint").isVisible(), "sixth tag blocked");
  await tagPage.locator("#chosen button").first().click();
  await pin.click();
  await tagPage.locator("#save").click();
  await tagPage.locator("#featured-tags [data-tag-id='meta-muse']").waitFor();
  await tagPage.reload();
  await tagPage.locator("#featured-tags [data-tag-id='meta-muse']").waitFor();
  const savedPins = await tagPage.locator("#featured-tags [data-tag-id]").evaluateAll(nodes => nodes.map(node => node.dataset.tagId));
  assert(savedPins.join() === "campaign,creative,placements,audiences,meta-muse", "pins persist in selection order");
  await tagPage.locator(".tag-chip--all").click();
  await tagPage.locator("#reset").click();
  await tagPage.locator("#save").click();
  await tagPage.locator("#featured-tags [data-tag-id='ai']").waitFor();
  await tagPage.close();

  const summaryTagPage = await browser.newPage();
  const summaryOnlyItem = {
    ...personalFeedV5Report.items[0], title: "General business update",
    presentation: { schemaVersion: "meta-ads-personal-feed-presentation/v3", locales: {
      en: { status: "missing", fields: { shortHeadline: { status: "missing", value: "hiddenword" }, summary: { status: "machine", value: "Muse contains uniqueword in this update." } } },
      ja: { status: "missing", fields: { shortHeadline: { status: "missing", value: null }, summary: { status: "reviewed", value: "Museと固有用語にも言及しています。" } } },
    } },
  };
  await summaryTagPage.route("**/personal-feed.json", (route) => route.fulfill({ json: { ...personalFeedV5Report, items: [summaryOnlyItem] } }));
  await summaryTagPage.goto(`${server.origin}/meta-ads-updates/ja/tags.html`, { waitUntil: "networkidle" });
  assert((await summaryTagPage.locator(".tags-header").textContent()).includes("記事の主題とは限らず"), "tag directory must explain mentions");
  assert((await summaryTagPage.getByRole("link", { name: /Meta Muse/ }).textContent()).includes("1件"), "summary match must count one article even if both locales match");
  await summaryTagPage.getByRole("link", { name: /Meta Muse/ }).click();
  await summaryTagPage.locator(".update-card").first().waitFor();
  assert(await summaryTagPage.locator(".update-card").count() === 1, "summary-only match must appear in the filtered list");
  await summaryTagPage.fill("#query-filter", "固有用語");
  assert(await summaryTagPage.locator(".update-card").count() === 1, "Japanese summary must be searchable with an active tag");
  await summaryTagPage.fill("#query-filter", "UNIQUEWORD");
  assert(await summaryTagPage.locator(".update-card").count() === 1, "English summary must be searchable case-insensitively on the Japanese page");
  await summaryTagPage.fill("#query-filter", "hiddenword");
  assert(await summaryTagPage.locator(".update-card").count() === 0, "missing fields must not be searchable");
  await summaryTagPage.fill("#query-filter", "absentword");
  assert(await summaryTagPage.locator("#empty-state").isVisible(), "no-match search must display the empty state");
  await summaryTagPage.goto(`${server.origin}/meta-ads-updates/?q=${encodeURIComponent("固有用語")}`, { waitUntil: "networkidle" });
  assert(await summaryTagPage.locator(".update-card").count() === 1, "Japanese summary must be searchable on the English page");
  await summaryTagPage.close();

  for (const viewport of viewports) {
    const page = await browser.newPage({ viewport: { width: viewport.width, height: viewport.height } });
    const consoleErrors = [];
    const pageErrors = [];
    page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
    page.on("pageerror", (error) => pageErrors.push(error.message));
    const label = `personal-feed/${viewport.name}`;
    await page.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=1`, { waitUntil: "networkidle" });
    assert(await page.locator("#unofficial-notice").isVisible(), `${label}: non-official notice is missing`);
    assert(await page.locator(".update-card").count() === 3, `${label}: personal feed cards are missing`);
    assert(await page.locator("#official-list .card-heading, #unofficial-list .card-heading").count() === 0, `${label}: per-item source label and source name must not appear in the list`);
    assert(await page.locator(".update-title-link").count() === 3, `${label}: headline detail links are missing`);
    assert(await page.locator(".detail-link").count() === 0, `${label}: redundant detail buttons must not be rendered`);
    assert(await page.locator(".source-link").count() === 0, `${label}: Personal Feed list must not expose article links directly`);
    assert((await page.locator(".update-card h2").allTextContents()).includes("Meta Ads APIの観測"), `${label}: generated Japanese headline is missing from the list`);
    assert(await page.locator(".update-summary").count() === 2, `${label}: summaries must appear only for completed presentations`);
    assert((await page.locator(".update-summary").allTextContents()).includes("Meta Ads APIに関する観測記事です。"), `${label}: completed Japanese summary is missing from the list`);
    assert(await page.locator(".update-summary").first().evaluate((node) => getComputedStyle(node).whiteSpace) === "nowrap", `${label}: list summary must stay on one line`);
    assert(await page.locator("#source-filter, #priority-filter, #reset-button").count() === 0, `${label}: removed filters must not appear`);
    assert(await page.locator(".unofficial-copy").count() === 0, `${label}: per-card non-official warning must not be rendered`);
    assert(await page.locator("#official-list .list-dates, #unofficial-list .list-dates").count() === 0, `${label}: publication, update, and first-observed dates must not appear in the list`);
    assert(!(await page.locator(".fact-label").allTextContents()).includes("対象"), `${label}: target platform must not be shown on the Personal Feed list`);
    assert(await page.locator("#official-list .fact-grid, #unofficial-list .fact-grid").count() === 0, `${label}: full metadata cards must not remain in the compact list`);
    assert(!(await page.locator(".fact-label").allTextContents()).includes("最終確認"), `${label}: automated observation timestamp must not be shown as human confirmation`);
    assert(await page.locator(".masthead").textContent().then((text) => !text.includes("Personal information feed") && !text.includes("個人・同僚向けフィード")), `${label}: removed personal-feed copy is still visible`);
    const personalColumns = await page.locator("#unofficial-list").evaluate((node) => getComputedStyle(node).gridTemplateColumns.trim().split(/\s+/).length);
    const expectedColumns = 1;
    assert(personalColumns === expectedColumns, `${label}: expected ${expectedColumns} personal-feed column(s), found ${personalColumns}`);
    assert(await page.locator(".source-link").evaluateAll((links) => links.every((link) => link.href.startsWith("https://") && link.target === "_blank" && link.rel.includes("noreferrer"))), `${label}: source links are unsafe`);
    assert(consoleErrors.length === 0 && pageErrors.length === 0, `${label}: runtime errors: ${[...consoleErrors, ...pageErrors].join("; ")}`);
    await assertTokens(page);
    await assertAccessibilityAndLayout(page, label);
    if (viewport.name === "desktop") {
      await page.locator('#feed-jumps a[href="#unofficial-group"]').click();
      assert(new URL(page.url()).hash === "#unofficial-group", "unofficial jump must target its section");
      assert(await page.locator('a[href="#top"]').count() === 0, "back-to-top link must be absent");
      await page.locator('#feed-jumps a[href="#official-group"]').click();
      assert(new URL(page.url()).hash === "#official-group", "official jump must target its section");
      await page.fill("#query-filter", "表示変更");
      assert(!(await page.locator('#feed-jumps a[href="#official-group"]').isVisible()), "jump to a filtered-out section must be hidden");
      assert(await page.locator(".update-card").count() === 1, "personal feed query filter failed");
      assert(await page.locator("#unofficial-notice").isVisible(), "unofficial notice must remain visible when an unofficial article matches");
      await page.fill("#query-filter", "Meta公式の製品更新");
      assert(!(await page.locator("#unofficial-group").isVisible()), "unofficial section must be hidden when no unofficial articles match");
      await page.fill("#query-filter", "");
      assert(await page.locator(".update-card").count() === 3, "clearing the query must restore results");
    }
    if (artifactDirectory) {
      await page.screenshot({ path: path.join(artifactDirectory, `personal-feed-${viewport.name}-viewport.png`) });
      await page.screenshot({ path: path.join(artifactDirectory, `personal-feed-${viewport.name}-full-page.png`), fullPage: true });
    }
    await page.close();
  }

  const v3List = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const v3ListConsoleErrors = [];
  const v3ListPageErrors = [];
  v3List.on("console", (message) => { if (message.type() === "error") v3ListConsoleErrors.push(message.text()); });
  v3List.on("pageerror", (error) => v3ListPageErrors.push(error.message));
  await v3List.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=v3`, { waitUntil: "networkidle" });
  assert(await v3List.locator(".update-card").count() === personalFeedV3Report.items.length, "v3 Personal Feed list did not render");
  assert((await v3List.locator(".update-card h2").allTextContents()).includes("Meta広告の計測機能を更新"), "v3 list did not use its Japanese locale overlay");
  assert(await v3List.locator(".lane-label").count() === 0, "v3 items must not be labelled as ACTION or WATCH");
  assert(await v3List.locator("#official-group").isVisible(), "v3 list must group official items without an ACTION heading");
  assert(await v3List.locator(".update-title-link").first().getAttribute("href").then((href) => href?.includes("personal-fixture=v3")), "v3 detail links did not retain the fixed fixture selector");
  assert(await v3List.locator(".update-card").allTextContents().then((cards) => !cards.join(" ").includes("machine") && !cards.join(" ").includes("missing")), "v3 list must not expose presentation status");
  assert(v3ListConsoleErrors.length === 0 && v3ListPageErrors.length === 0, `v3 Personal Feed list runtime errors: ${[...v3ListConsoleErrors, ...v3ListPageErrors].join("; ")}`);
  await assertTokens(v3List);
  await assertAccessibilityAndLayout(v3List, "personal-feed-v3/desktop");
  await v3List.locator(".update-title-link").first().click();
  await v3List.waitForURL(/detail\.html\?/);
  assert(await v3List.locator(".lane-label").count() === 0, "v3 detail must not show an ACTION or WATCH label");
  assert(!(await v3List.locator(".fact-label").allTextContents()).includes("レーン"), "v3 detail must not show a lane fact");
  await v3List.close();

  const v4List = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await v4List.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=v4`, { waitUntil: "networkidle" });
  assert(await v4List.locator(".update-card").count() === 2, "v4 items must remain readable after the v5 UI update");
  assert(await v4List.locator("#official-group").isVisible(), "v4 official group is missing");
  assert(await v4List.locator("#unofficial-group").isVisible(), "v4 unofficial group is missing");
  assert(await v4List.locator(".lane-label").count() === 0, "v4 must not expose legacy lane labels");
  await assertAccessibilityAndLayout(v4List, "personal-feed-v4/desktop");
  await v4List.locator("#unofficial-list .update-title-link").click();
  await v4List.waitForURL(/detail\.html\?/);
  assert(await v4List.locator(".lane-label").count() === 0, "v4 detail must not expose legacy lane labels");
  assert(!(await v4List.locator(".fact-label").allTextContents()).includes("レーン"), "v4 detail must not expose a legacy lane fact");
  await v4List.close();

  const v5List = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await v5List.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=v5`, { waitUntil: "networkidle" });
  assert(await v5List.locator(".update-card").count() === personalFeedV5Report.items.length - 1, "v5 regular Personal Feed cards did not render");
  assert(new Date(personalFeedV5Report.generatedAt) - new Date("2024-12-02") > 365 * 86400000, "the Engineering reference fixture must be over 365 days old");
  assert(await v5List.locator('a[href*="engineering.fb.com"]').count() === 0, "an old Engineering reference must not appear in the list");
  assert(await v5List.locator("#sdk-group").isVisible(), "v5 SDK releases must be an independent group");
  assert((await v5List.locator("#sdk-group").textContent()).includes("SDK更新ログ"), "v5 SDK group heading is missing");
  assert(await v5List.locator("#sdk-list .sdk-update-log-item").count() === 1, "v5 SDK release log item is missing");
  assert(await v5List.locator("#sdk-list .update-card, #sdk-list .detail-link, #sdk-list .origin-label, #sdk-list .fact-grid").count() === 0, "v5 SDK release must only expose the compact log fields");
  assert(await v5List.locator("#sdk-list .sdk-update-log-link").evaluate((link) => link.href.startsWith("https://") && link.target === "_blank" && link.rel.includes("noreferrer")), "v5 SDK log link is unsafe");
  assert(await v5List.evaluate(() => document.querySelector("#unofficial-group").compareDocumentPosition(document.querySelector("#sdk-group")) & Node.DOCUMENT_POSITION_FOLLOWING), "v5 SDK log must follow the regular news groups");
  await v5List.fill("#query-filter", "v27.0.0");
  assert(await v5List.locator("#sdk-list .sdk-update-log-item").count() === 1, "v5 SDK query filter must search release titles");
  await v5List.fill("#query-filter", "");
  assert(await v5List.locator(".update-card").count() === personalFeedV5Report.items.length - 1 && await v5List.locator("#sdk-list .sdk-update-log-item").count() === 1, "v5 reset must restore cards and the SDK update log");
  assert(await v5List.locator(".lane-label").count() === 0, "v5 list must not expose a lane label");
  await assertAccessibilityAndLayout(v5List, "personal-feed-v5/desktop");
  if (artifactDirectory) {
    await v5List.screenshot({ path: path.join(artifactDirectory, "personal-feed-v5-desktop-viewport.png") });
    await v5List.screenshot({ path: path.join(artifactDirectory, "personal-feed-v5-desktop-full-page.png"), fullPage: true });
  }
  await v5List.close();

  const referencedItem = personalFeedV5Report.items.find((item) => item.sourceId === "social-media-today-meta-ads");
  for (const [locale, width] of [["ja", 375], ["ja", 1440], ["en", 375], ["en", 1440]]) {
    const referencesDetail = await browser.newPage({ viewport: { width, height: 900 } });
    const prefix = locale === "ja" ? "ja/" : "";
    await referencesDetail.goto(`${server.origin}/meta-ads-updates/${prefix}detail.html?id=${referencedItem.id}&personal-fixture=v5`, { waitUntil: "networkidle" });
    assert(await referencesDetail.locator("#detail-official-references").isVisible(), "unofficial detail must show discovered Meta references");
    assert((await referencesDetail.locator("#detail-heading").textContent()).includes(locale === "ja" ? "非公式" : "Unofficial"), "references must not promote the article");
    const links = referencesDetail.locator("#detail-official-references-list a");
    assert(await links.count() === 2, "duplicate and invalid references must not render");
    assert(await links.first().evaluate((link) => link.href === "https://www.facebook.com/business/help/1546753450586085/" && link.target === "_blank" && link.rel.includes("noreferrer")), "existing reference link is unsafe");
    const engineering = links.last();
    assert(await engineering.getAttribute("href") === engineeringReference, "old Engineering reference lost its canonical target");
    assert(await engineering.evaluate((link) => link.target === "_blank" && link.relList.contains("noopener") && link.relList.contains("noreferrer")), "Engineering reference must isolate the external tab");
    assert((await engineering.textContent()).includes("2024-12-02"), "Engineering reference must show the article date");
    await engineering.focus();
    assert(await engineering.evaluate((link) => link === document.activeElement && getComputedStyle(link).outlineStyle !== "none"), "Engineering reference must show keyboard focus");
    await assertDetailAccessibilityAndLayout(referencesDetail, `personal-detail-references/${locale}-${width}`);
    if (artifactDirectory) {
      await referencesDetail.screenshot({ path: path.join(artifactDirectory, `engineering-reference-${locale}-${width}.png`), fullPage: true });
    }
    await referencesDetail.close();
  }

  const officialDetail = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const officialItem = personalFeedV5Report.items.find((item) => item.sourceId === "meta-product-news-rss");
  await officialDetail.goto(`${server.origin}/meta-ads-updates/ja/detail.html?id=${officialItem.id}&personal-fixture=v5`, { waitUntil: "networkidle" });
  assert((await officialDetail.locator("#detail-heading").textContent()).includes("Meta公式"), "official fixture must remain official");
  assert(!(await officialDetail.locator("#detail-official-references").isVisible()), "official detail must not show the unofficial reference section");
  await assertDetailAccessibilityAndLayout(officialDetail, "personal-detail-official/desktop");
  await officialDetail.close();

  const fieldsList = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const fieldsItem = personalFeedV5FieldsReport.items[0];
  const fieldsHeadline = fieldsItem.presentation.locales.ja.fields.shortHeadline.value;
  await fieldsList.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=fields`, { waitUntil: "networkidle" });
  assert((await fieldsList.locator(".update-card h2").allTextContents()).includes(fieldsHeadline), "v3 fields list must retain a completed headline when the sibling summary is missing");
  assert(await fieldsList.locator(`.update-title-link[href*="id=${fieldsItem.id}"]`).locator("xpath=../..").locator(".update-summary").count() === 0, "v3 fields list must omit missing Japanese summaries");
  await assertAccessibilityAndLayout(fieldsList, "personal-feed-v3-fields/desktop");
  await fieldsList.locator(`.update-title-link[href*="id=${fieldsItem.id}"]`).click();
  await fieldsList.waitForURL(/detail\.html\?/);
  assert(await fieldsList.locator("#detail-title").textContent() === fieldsHeadline, "v3 fields detail must use the completed headline");
  assert((await fieldsList.locator("#detail-summary").textContent()).includes("要約は利用できません"), "v3 fields detail must show the missing summary fallback only for that field");
  assert((await fieldsList.locator("#detail-presentation-status").textContent()).includes("要約なし"), "v3 fields detail must expose the incomplete presentation status");
  await fieldsList.close();

  const v5Mobile = await browser.newPage({ viewport: { width: 375, height: 667 } });
  await v5Mobile.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=v5`, { waitUntil: "networkidle" });
  assert(await v5Mobile.locator("#sdk-list .sdk-update-log-item").count() === 1, "v5 mobile SDK update log item is missing");
  await assertAccessibilityAndLayout(v5Mobile, "personal-feed-v5/mobile");
  if (artifactDirectory) {
    await v5Mobile.screenshot({ path: path.join(artifactDirectory, "personal-feed-v5-mobile-viewport.png") });
    await v5Mobile.screenshot({ path: path.join(artifactDirectory, "personal-feed-v5-mobile-full-page.png"), fullPage: true });
  }
  await v5Mobile.close();

  for (const viewport of [viewports[0], viewports[2]]) {
    const page = await browser.newPage({ viewport: { width: viewport.width, height: viewport.height } });
    const consoleErrors = [];
    const pageErrors = [];
    page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
    page.on("pageerror", (error) => pageErrors.push(error.message));
    const label = `personal-detail/${viewport.name}`;
    await page.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=1`, { waitUntil: "networkidle" });
    await page.fill("#query-filter", "表示変更");
    const href = await page.locator(".update-title-link").getAttribute("href");
    assert(href?.includes("personal-fixture=1") && href.includes("q=%E8%A1%A8%E7%A4%BA%E5%A4%89%E6%9B%B4"), `${label}: detail link did not preserve search`);
    await page.locator(".update-title-link").click();
    await page.waitForURL(/detail\.html\?/);
    assert(await page.locator("#detail-card").isVisible(), `${label}: detail card is missing`);
    assert((await page.locator("#detail-title").textContent()).includes("Meta Adsの表示変更"), `${label}: Japanese short headline is missing`);
    assert((await page.locator("#detail-summary").textContent()).includes("要約は利用できません"), `${label}: pending-summary fallback is missing`);
    assert((await page.locator("#detail-original-title").textContent()).includes("Meta Adsの表示変更"), `${label}: original title is missing`);
    assert(!(await page.locator(".fact-label").allTextContents()).includes("最終確認"), `${label}: automated observation timestamp must not be shown on detail page`);
    assert(await page.locator("#detail-unofficial-notice").isVisible(), `${label}: non-official notice is missing`);
    assert(!(await page.locator("#detail-official-references").isVisible()), `${label}: empty official references must be hidden`);
    const detailNotice = await page.locator("#detail-unofficial-notice").textContent();
    assert(detailNotice.includes("公式情報で確認できない内容もあるため") && detailNotice.includes("複数の情報源や実環境で追加確認"), `${label}: detail notice must explain that official confirmation may not exist`);
    assert(await page.locator("#detail-source-link").evaluate((link) => link.href.startsWith("https://") && link.target === "_blank" && link.rel.includes("noreferrer")), `${label}: source link is unsafe`);
    assert((await page.locator("#back-link").getAttribute("href")).includes("q="), `${label}: back link did not preserve search`);
    assert(consoleErrors.length === 0 && pageErrors.length === 0, `${label}: runtime errors: ${[...consoleErrors, ...pageErrors].join("; ")}`);
    await assertDetailAccessibilityAndLayout(page, label);
    if (artifactDirectory) {
      await page.screenshot({ path: path.join(artifactDirectory, `personal-detail-${viewport.name}-viewport.png`) });
      await page.screenshot({ path: path.join(artifactDirectory, `personal-detail-${viewport.name}-full-page.png`), fullPage: true });
    }
    await page.locator("#back-link").click();
    await page.waitForURL(/\/ja\/\?/);
    assert(await page.locator("#query-filter").inputValue() === "表示変更", `${label}: query filter was not restored`);
    await page.close();
  }

  const missingDetail = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await missingDetail.goto(`${server.origin}/meta-ads-updates/ja/detail.html?id=missing-item&personal-fixture=1`, { waitUntil: "networkidle" });
  assert(await missingDetail.locator("#detail-error").isVisible(), "missing detail must show a safe error state");
  assert(!(await missingDetail.locator("#detail-card").isVisible()), "missing detail must not show a card");
  await missingDetail.close();

  const generatedDetail = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await generatedDetail.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: server.origin });
  await generatedDetail.goto(`${server.origin}/meta-ads-updates/ja/detail.html?id=search-engine-land-meta-rss-bbbbbbbbbbbbbbbbbbbb&personal-fixture=1`, { waitUntil: "networkidle" });
  assert((await generatedDetail.locator("#detail-title").textContent()) === "Meta Ads APIの観測", "generated detail must use the Japanese short headline");
  assert((await generatedDetail.locator("#detail-summary").textContent()).includes("Meta Ads APIに関する観測記事です。"), "generated detail must display the Japanese summary");
  assert(await generatedDetail.locator("#detail-unofficial-notice").isVisible(), "generated non-official detail must show the notice");
  await generatedDetail.locator("#detail-copy-email").click();
  assert((await generatedDetail.evaluate(() => navigator.clipboard.readText())) === "Meta Ads APIの観測\n\nAI生成の要約\nMeta Ads APIに関する観測記事です。\n\n原文（非公式：Search Engine Land (Meta / PPC)）\nMeta Ads APIの観測記事\nhttps://searchengineland.com/meta-ads-api/", "Japanese email copy must contain only plain text with the summary, original title and URL");
  assert((await generatedDetail.locator("#detail-copy-status").textContent()) === "メール用テキストをコピーしました", "Japanese copy confirmation is missing");
  await generatedDetail.evaluate(() => Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: async () => { throw new Error("denied"); } } }));
  await generatedDetail.locator("#detail-copy-email").click();
  assert((await generatedDetail.locator("#detail-copy-status").textContent()).includes("コピーできませんでした"), "clipboard failure must not be reported as a successful copy");
  await generatedDetail.close();

  const favoritesPage = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await favoritesPage.goto(`${server.origin}/meta-ads-updates/ja/?personal-fixture=1`, { waitUntil: "networkidle" });
  await favoritesPage.evaluate(() => window.localStorage.clear());
  await favoritesPage.reload({ waitUntil: "networkidle" });
  const favoriteCard = favoritesPage.locator(".update-card").filter({ hasText: "Meta Ads APIの観測" });
  const favorite = favoriteCard.locator(".favorite-button");
  assert(await favorite.count() === 1, "personal feed cards must expose one personal favorite button");
  assert(await favorite.getAttribute("aria-pressed") === "false", "unstarred items must expose their initial state");
  await favorite.click();
  assert(await favorite.getAttribute("aria-pressed") === "true", "favorite button did not add the item");
  assert(await favorite.getAttribute("aria-label") === "お気に入りから削除", "favorite button does not explain how to remove the item");
  await favoritesPage.reload({ waitUntil: "networkidle" });
  const reloadedCard = favoritesPage.locator(".update-card").filter({ hasText: "Meta Ads APIの観測" });
  assert(await reloadedCard.locator(".favorite-button").getAttribute("aria-pressed") === "true", "favorite state must persist after a reload");
  await reloadedCard.locator(".update-title-link").click();
  await favoritesPage.waitForURL(/detail\.html\?/);
  assert(await favoritesPage.locator("#detail-favorite").getAttribute("aria-pressed") === "true", "detail page must share the card favorite state");
  await favoritesPage.locator("#detail-favorite").click();
  assert(await favoritesPage.locator("#detail-favorite").getAttribute("aria-pressed") === "false", "detail favorite button did not remove the item");
  await assertDetailAccessibilityAndLayout(favoritesPage, "personal-detail-favorites/desktop");
  await favoritesPage.close();

  const v3MachineDetail = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await v3MachineDetail.goto(`${server.origin}/meta-ads-updates/ja/detail.html?id=meta-product-news-rss-aaaaaaaaaaaaaaaaaaaa&personal-fixture=v3`, { waitUntil: "networkidle" });
  assert((await v3MachineDetail.locator("#detail-title").textContent()) === "Meta広告の計測機能を更新", "v3 detail must use the Japanese locale headline");
  assert((await v3MachineDetail.locator("#detail-summary").textContent()).includes("広告主向け計測機能の更新"), "v3 detail must use the Japanese locale summary");
  assert((await v3MachineDetail.locator("#detail-facts").textContent()).includes("Metaプラットフォーム全般"), "v3 detail must translate platform IDs for the current Japanese UI");
  assert(!(await v3MachineDetail.locator("#detail-unofficial-notice").isVisible()), "v3 official detail must not show an unofficial notice");
  await v3MachineDetail.close();

  const v3MissingDetail = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await v3MissingDetail.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: server.origin });
  await v3MissingDetail.goto(`${server.origin}/meta-ads-updates/ja/detail.html?id=social-media-today-meta-ads-bbbbbbbbbbbbbbbbbbbb&personal-fixture=v3`, { waitUntil: "networkidle" });
  assert((await v3MissingDetail.locator("#detail-title").textContent()) === "Meta Ads source article", "v3 missing detail must fall back to the original title");
  assert((await v3MissingDetail.locator("#detail-summary").textContent()).includes("要約は利用できません"), "v3 missing detail must show the Japanese fallback");
  assert(await v3MissingDetail.locator("#detail-unofficial-notice").isVisible(), "v3 unofficial detail must show the notice");
  await v3MissingDetail.locator("#detail-copy-email").click();
  const missingCopy = await v3MissingDetail.evaluate(() => navigator.clipboard.readText());
  assert(missingCopy.startsWith("Meta Ads source article\n\n原文（非公式：") && !missingCopy.includes("要約は利用できません") && !missingCopy.includes("要約なし"), "missing summary must not be copied as content");
  await v3MissingDetail.close();

  const productionDetail = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const legacyItem = personalFeedReport.items[0];
  await productionDetail.goto(`${server.origin}/meta-ads-updates/detail.html?id=${encodeURIComponent(legacyItem.id)}`, { waitUntil: "networkidle" });
  assert(await productionDetail.locator("#detail-card").isVisible(), "v1 production feed detail must render");
  const productionEnglish = legacyItem.presentation?.schemaVersion === "meta-ads-personal-feed-presentation/v3"
    ? {
        shortHeadline: legacyItem.presentation.locales?.en?.fields?.shortHeadline?.value || null,
        summary: legacyItem.presentation.locales?.en?.fields?.summary?.value || null
      }
    : legacyItem.presentation?.schemaVersion === "meta-ads-personal-feed-presentation/v2"
      ? legacyItem.presentation.locales?.en
      : null;
  const expectedProductionTitle = productionEnglish?.shortHeadline || legacyItem.title;
  assert((await productionDetail.locator("#detail-title").textContent()) === expectedProductionTitle, "English production detail must use the English headline or original title");
  const expectedProductionSummary = productionEnglish?.summary || "Summary not available. Review the original source.";
  assert((await productionDetail.locator("#detail-summary").textContent()).includes(expectedProductionSummary), "English production detail must use the English summary or fallback");
  await productionDetail.close();

  for (const viewport of [viewports[0], viewports[2]]) {
    const page = await browser.newPage({ viewport: { width: viewport.width, height: viewport.height } });
    const label = `delayed-recovery/${viewport.name}`;
    await page.goto(`${server.origin}/meta-ads-updates/index.html?fixture=delayed-recovery`, { waitUntil: "networkidle" });
    assert(await page.locator("#recovery-banner").isVisible(), `${label}: delayed-recovery banner is missing`);
    assert((await page.locator("#recovery-banner").textContent()).includes("Friday 17:00 MYT cutoff"), `${label}: delayed-recovery banner is misleading`);
    assert(!(await page.locator("#demo-banner").isVisible()), `${label}: delayed recovery must not be labelled as a demo`);
    assert(await page.locator("#update-list .update-card").count() === 3, `${label}: recovery cards are missing`);
    await assertTokens(page);
    await assertAccessibilityAndLayout(page, label);
    if (artifactDirectory) {
      await page.screenshot({ path: path.join(artifactDirectory, `delayed-recovery-${viewport.name}-viewport.png`) });
      await page.screenshot({ path: path.join(artifactDirectory, `delayed-recovery-${viewport.name}-full-page.png`), fullPage: true });
    }
    await page.close();
  }

  for (const viewport of [viewports[0], viewports[2]]) {
    const page = await browser.newPage({ viewport: { width: viewport.width, height: viewport.height } });
    const consoleErrors = [];
    const pageErrors = [];
    page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
    page.on("pageerror", (error) => pageErrors.push(error.message));
    const label = `demo/${viewport.name}`;
    await page.goto(`${server.origin}/meta-ads-updates/index.html?demo=1`, { waitUntil: "networkidle" });
    assert(await page.locator("#demo-banner").isVisible(), `${label}: demo banner is missing`);
    assert(await page.locator("#demo-banner").evaluate((node) => node.textContent.replace(/\s+/g, " ").trim()) === "デモ環境 架空データを表示しています。実運用の承認・判断には使用しないでください。", `${label}: demo banner text changed`);
    assert(await page.locator("#update-list .update-card").count() === demoReport.items.length, `${label}: unexpected demo card count`);
    assert((await page.locator("#result-summary").textContent()).includes("デモ用の架空更新"), `${label}: demo summary is misleading`);
    assert(await page.locator(".source-link").evaluateAll((links) => links.every((link) =>
      link.textContent === "公式ソース例を開く" &&
      link.href.startsWith("https://") &&
      link.target === "_blank" &&
      link.rel.includes("noreferrer") &&
      !link.href.includes("example.test")
    )), `${label}: demo source links are unsafe or misleading`);
    assert(consoleErrors.length === 0 && pageErrors.length === 0, `${label}: runtime errors: ${[...consoleErrors, ...pageErrors].join("; ")}`);
    await assertTokens(page);
    await assertAccessibilityAndLayout(page, label);
    if (artifactDirectory) {
      await page.screenshot({ path: path.join(artifactDirectory, `demo-${viewport.name}-viewport.png`) });
      await page.screenshot({ path: path.join(artifactDirectory, `demo-${viewport.name}-full-page.png`), fullPage: true });
    }
    if (viewport.name === "desktop") {
      await page.fill("#query-filter", "設定手順B");
      assert(await page.locator("#update-list .update-card").count() === 1, "demo query filter failed");
      await page.fill("#query-filter", "no-such-update");
      assert(await page.locator("#update-list .update-card").count() === 0, "demo search must show no results");
      assert(await page.locator("#empty-state").isVisible(), "demo filtered empty state is missing");
      await page.fill("#query-filter", "");
      assert(await page.locator("#update-list .update-card").count() === demoReport.items.length, "demo reset failed");
    }
    await page.close();
  }

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(`${server.origin}/meta-ads-updates/index.html?fixture=normal-week`, { waitUntil: "networkidle" });
  assert(await page.locator("#update-list .update-card").count() === 3, "normal-week initial count must be three");
  await page.fill("#query-filter", "設定手順B");
  assert(await page.locator("#update-list .update-card").count() === 1, "query filter failed");
  await page.close();
  const englishList = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await englishList.goto(`${server.origin}/meta-ads-updates/?personal-fixture=v3&source=meta-product-news-rss&type=official&q=measurement`, { waitUntil: "networkidle" });
  assert(await englishList.locator("html").getAttribute("lang") === "en", "root route must be English");
  assert((await englishList.locator("#official-list h2").textContent()) === "Meta Ads measurement update", "English route must use the English overlay");
  assert((await englishList.locator("#official-list .update-summary").textContent()) === "Meta announced an update for advertisers using measurement tools.", "English list must show its completed one-line summary");
  assert(await englishList.locator(".update-card").allTextContents().then((cards) => !cards.join(" ").includes("machine") && !cards.join(" ").includes("missing")), "list cards must not expose generation status");
  assert(await englishList.locator("#locale-ja").getAttribute("href").then((href) => href === "/meta-ads-updates/ja/?q=measurement&personal-fixture=v3"), "language switch must retain search and ignore removed filters");
  assert(await englishList.locator("#canonical-link").getAttribute("href") === "https://ysmsnsmr.github.io/meta-ads-updates/", "English list canonical is incorrect");
  assert(await englishList.locator("#alternate-ja").getAttribute("href") === "https://ysmsnsmr.github.io/meta-ads-updates/ja/", "English list hreflang is incorrect");
  await assertAccessibilityAndLayout(englishList, "english-list/desktop");
  await englishList.locator(".update-title-link").click();
  await englishList.waitForURL(/detail\.html\?/);
  assert((await englishList.locator("#detail-title").textContent()) === "Meta Ads measurement update", "English detail must use the English overlay");
  assert((await englishList.locator("#detail-presentation-status").textContent()) === "Machine-generated summary", "detail must disclose a machine-generated summary");
  assert(await englishList.locator('meta[name="robots"]').getAttribute("content") === "noindex,follow", "detail must be noindex,follow");
  assert(await englishList.locator("#canonical-link").getAttribute("href").then((href) => href?.startsWith("https://ysmsnsmr.github.io/meta-ads-updates/detail.html?id=")), "English detail canonical is incorrect");
  assert(await englishList.locator("#alternate-ja").getAttribute("href").then((href) => href?.startsWith("https://ysmsnsmr.github.io/meta-ads-updates/ja/detail.html?id=")), "English detail hreflang is incorrect");
  assert(await englishList.locator("#locale-ja").getAttribute("href").then((href) => href?.includes("/ja/detail.html?id=") && href.includes("q=measurement") && !href.includes("source=") && !href.includes("type=")), "detail language switch must retain search and omit removed filters");
  await englishList.context().grantPermissions(["clipboard-read", "clipboard-write"], { origin: server.origin });
  await englishList.locator("#detail-copy-email").click();
  const englishCopy = await englishList.evaluate(() => navigator.clipboard.readText());
  assert(englishCopy === "Meta Ads measurement update\n\nMachine-generated summary\nMeta announced an update for advertisers using measurement tools.\n\nOriginal source (Official: Meta Newsroom Product News)\nMeta Ads measurement update\nhttps://about.fb.com/news/2026/09/meta-ads-measurement-update/", "English email copy must contain the localized headline, summary and source URL");
  await englishList.close();

  const englishMissing = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await englishMissing.goto(`${server.origin}/meta-ads-updates/detail.html?id=social-media-today-meta-ads-bbbbbbbbbbbbbbbbbbbb&personal-fixture=v3`, { waitUntil: "networkidle" });
  assert((await englishMissing.locator("#detail-summary").textContent()) === "Summary not available. Review the original source.", "English detail must describe a missing summary without invention");
  assert((await englishMissing.locator("#detail-presentation-status").textContent()) === "Summary not available", "missing summary status is absent");
  await englishMissing.close();

  const japaneseDemoRedirect = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await japaneseDemoRedirect.goto(`${server.origin}/meta-ads-updates/?demo=1`, { waitUntil: "networkidle" });
  assert(new URL(japaneseDemoRedirect.url()).pathname === "/meta-ads-updates/ja/", "root demo URL must redirect to the Japanese demo route");
  assert(await japaneseDemoRedirect.locator("#locale-en").getAttribute("href") === "/meta-ads-updates/", "Japanese demo must not carry its demo query into a normal language route");
  await japaneseDemoRedirect.close();
  console.log(`PASS: production UI ${caseCount}/15 fixture viewport cases plus English/Japanese routes, detail status, SEO metadata, demo redirect, and existing E2E flows`);
} finally {
  await browser.close();
  await server.close();
}
