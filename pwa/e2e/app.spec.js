import { test, expect } from "@playwright/test";
import fs from "fs";

const SHOTS = "e2e/__screens__";
fs.mkdirSync(SHOTS, { recursive: true });

const CATALOG = [{
  id: "synthetic",
  title_jp: "星見高校の屋上で",
  title_en: "On the Rooftop of Hoshimi High",
  counts: { paragraph: 118 },
  has_audio: false,
  size_bytes: 163840,
  audio_size_bytes: 0,
}];

// Mock the entire backend; the real App + sql.js + OPFS run for real.
async function mockBackend(page, logs) {
  await page.route(/\/bundles$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify(CATALOG) }));
  await page.route(/\/bundles\/synthetic$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/vnd.sqlite3",
      path: "e2e/fixtures/synthetic.sqlite" }));
  await page.route(/\/bundles\/synthetic\/audio/, (r) =>
    r.fulfill({ status: 404, body: "no audio" }));
  await page.route(/\/voices\/edge/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify([{ id: "ja-JP-KeitaNeural", label: "Keita" }]) }));
  await page.route(/\/voices\/offline/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify({ en: [], jp: [] }) }));
  await page.route(/\/tts$/, (r) => {
    try { logs.tts.push(JSON.parse(r.request().postData() || "{}")); } catch { /* */ }
    return r.fulfill({ status: 200, contentType: "audio/wav",
      body: Buffer.from("RIFF0000WAVEfmt ", "binary") });
  });
  await page.route(/\/srs\/sync$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify({ cards: [], applied: 0, ignored: 0 }) }));
  await page.route(/\/ask$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify({ answer: "mock answer", model: "mock", cached: false }) }));
  await page.route(/\/ingest\/upload$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify({ job_id: "job1" }) }));
  await page.route(/\/ingest\/job1$/, (r) =>
    r.fulfill({ status: 200, contentType: "application/json",
      body: JSON.stringify({ status: "done", bundle_id: "synthetic" }) }));
}

async function openApp(page) {
  const logs = { tts: [] };
  await mockBackend(page, logs);
  await page.addInitScript(() => {
    try { localStorage.clear(); } catch { /* */ }
  });
  await page.goto("/");
  await expect(page.locator(".library")).toBeVisible();
  return logs;
}

test("library lists the server catalog", async ({ page }) => {
  await openApp(page);
  await expect(page.getByText("On the server")).toBeVisible();
  await expect(page.getByText("星見高校の屋上で")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/app-01-library.png`, fullPage: true });
});

test("download a bundle, then open it in the reader", async ({ page }) => {
  await openApp(page);
  await page.getByText("星見高校の屋上で").click();          // download (server card)
  // after download it appears under "On this device"
  await expect(page.getByText("On this device")).toBeVisible();
  const deviceCard = page.locator(".library-card", { hasText: "星見高校の屋上で" }).first();
  await expect(deviceCard).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/app-02-downloaded.png`, fullPage: true });

  // open it -> the real reader renders from the real sql.js bundle
  await deviceCard.locator(".library-card__main").click();
  await page.waitForSelector("[data-testid=para-chunk]", { timeout: 15000 });
  await expect(page.getByTestId("para-chunk").first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/app-03-reader-real-bundle.png`, fullPage: true });

  // granularity works on the real data
  const paraCount = await page.getByTestId("para-chunk").count();
  await page.getByTestId("gran-sentence").click();
  await expect.poll(async () => page.getByTestId("para-chunk").count())
    .toBeGreaterThan(paraCount);
  await page.screenshot({ path: `${SHOTS}/app-04-reader-sentence.png`, fullPage: true });
});

test("settings view opens", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "settings" }).click();
  await expect(page.getByText(/Server|Ask model|Theme|Storage/).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/app-05-settings.png`, fullPage: true });
});

test("review deck opens", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "review" }).click();
  await expect(page.getByText(/Review|Nothing due|due/).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/app-06-review.png`, fullPage: true });
});

test("add/ingest view opens", async ({ page }) => {
  await openApp(page);
  await page.getByRole("button", { name: "add book" }).click();
  await expect(page.getByText(/EPUB|Japanese|English|Compile|upload/i).first()).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/app-07-ingest.png`, fullPage: true });
});
