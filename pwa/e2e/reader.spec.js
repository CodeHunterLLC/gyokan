import { test, expect } from "@playwright/test";
import fs from "fs";

const SHOTS = "e2e/__screens__";
fs.mkdirSync(SHOTS, { recursive: true });

async function openReader(page, ttsLog, query = "") {
  await page.route("**/tts", async (route) => {
    let body = {};
    try { body = JSON.parse(route.request().postData() || "{}"); } catch { /* */ }
    ttsLog.push(body);
    await route.fulfill({ status: 200, contentType: "audio/wav",
      body: Buffer.from("RIFF0000WAVEfmt ", "binary") });
  });
  await page.goto(`/test/harness.html${query}`);
  await page.waitForSelector("[data-testid=para-chunk]");
}

test("granularity: paragraph→sentence→page changes the view", async ({ page }) => {
  const tts = [];
  await openReader(page, tts);
  await expect(page.getByTestId("para-chunk")).toHaveCount(2);
  await page.screenshot({ path: `${SHOTS}/01-paragraph.png`, fullPage: true });

  await page.getByTestId("gran-sentence").click();
  await expect(page.getByTestId("para-chunk")).toHaveCount(4);
  await page.screenshot({ path: `${SHOTS}/02-sentence.png`, fullPage: true });

  await page.getByTestId("gran-page").click();
  await expect(page.locator(".pager-controls")).toBeVisible();
  await expect(page.locator(".pager-controls__count")).toContainText("/");
  await page.screenshot({ path: `${SHOTS}/03-page.png`, fullPage: true });
});

test("word lookup is non-modal (no page dim) and speaks JP on second tap", async ({ page }) => {
  const tts = [];
  await openReader(page, tts);
  const tok = page.locator(".para-chunk__side--jp .tok-tappable").first();
  const word = (await tok.innerText()).trim();
  await tok.click();
  await expect(page.locator(".sheet-backdrop")).toHaveCount(0);   // no dark overlay
  await expect(page.locator(".sheet--lookup")).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/04-lookup-no-dim.png`, fullPage: true });

  await tok.click();                                               // second tap = speak
  await expect.poll(() => tts.length).toBeGreaterThan(0);
  const last = tts[tts.length - 1];
  expect(last.text).toContain(word);
  expect(String(last.voice)).toMatch(/ja-JP/);                     // JP voice
});

test("English word speaks with an English voice (language routing)", async ({ page }) => {
  const tts = [];
  await openReader(page, tts);
  const enWord = page.locator(".para-chunk__side--en .tok-tappable").first();
  await enWord.click();
  await enWord.click();
  await expect.poll(() => tts.length).toBeGreaterThan(0);
  expect(String(tts[tts.length - 1].voice)).toMatch(/en-/);
});

test("flip swaps JP/EN order; JP words still speak Japanese after flip", async ({ page }) => {
  const tts = [];
  await openReader(page, tts);
  const firstSide = () => page.locator(".para-chunk").first().locator(".para-chunk__side").first();
  await expect(firstSide()).toHaveClass(/para-chunk__side--jp/);
  await page.locator(".reader-flip").click();
  await expect(firstSide()).toHaveClass(/para-chunk__side--en/);
  await page.screenshot({ path: `${SHOTS}/05-flip.png`, fullPage: true });

  // JP side is now visually second, but its words must still use the JP voice.
  const jpTok = page.locator(".para-chunk__side--jp .tok-tappable").first();
  await jpTok.click();
  await jpTok.click();
  await expect.poll(() => tts.length).toBeGreaterThan(0);
  expect(String(tts[tts.length - 1].voice)).toMatch(/ja-JP/);
});

test("single-language flag swaps JP↔EN", async ({ page }) => {
  const tts = [];
  await openReader(page, tts, "?layout=jp");
  await expect(page.locator(".para-chunk__side--jp").first()).toBeVisible();
  await expect(page.locator(".para-chunk__side--en")).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/06-single-jp.png`, fullPage: true });

  await page.locator(".reader-swap").click();
  await expect(page.locator(".para-chunk__side--en").first()).toBeVisible();
  await expect(page.locator(".para-chunk__side--jp")).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/07-single-en.png`, fullPage: true });
});
