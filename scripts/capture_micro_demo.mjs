// Playwright demo: library → download micro → open reader → tap token
import { chromium } from 'playwright';
import { mkdir } from 'fs/promises';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(__dirname, '..', 'out', 'walkthrough');
const BASE = 'http://127.0.0.1:8500';

async function shot(page, name) {
  await page.screenshot({ path: path.join(OUT, name), fullPage: true });
  console.log('screenshot:', name);
}

(async () => {
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await shot(page, '01-library.png');

  const microCard = page.locator('.card').filter({ hasText: /Two Sentence|micro/i }).first();
  if (await microCard.count()) {
    await microCard.click();
    await page.waitForTimeout(2000);
    await shot(page, '02-after-download.png');
  }

  const stored = page.locator('h2:has-text("On this device") + .card, h2:has-text("On this device") ~ .card').first();
  const storedAlt = page.locator('.card').filter({ hasText: /stored offline/i }).first();
  const openTarget = (await storedAlt.count()) ? storedAlt : stored;
  if (await openTarget.count()) {
    await openTarget.click();
    await page.waitForTimeout(1200);
    await shot(page, '03-reader.png');

    const tok = page.locator('[data-testid="tok"]').first();
    if (await tok.count()) {
      await tok.click();
      await page.waitForTimeout(800);
      await shot(page, '04-lookup-sheet.png');
    }
  }

  await browser.close();
  console.log('done:', OUT);
})();
