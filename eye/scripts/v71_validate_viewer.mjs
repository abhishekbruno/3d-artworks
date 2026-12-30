import { chromium } from 'file:///D:/3d-artworks/eye/viewer/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import path from 'node:path';

const URL = 'http://127.0.0.1:8080';
const VAL_DIR = 'D:\\3d-artworks\\eye\\09_VALIDATION\\v71_viewer';
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
fs.mkdirSync(VAL_DIR, { recursive: true });

async function waitFrames(page, n = 12) {
  await page.evaluate((cnt) => new Promise((res) => {
    let i = 0;
    const step = () => { if (++i >= cnt) res(); else requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }), n);
}

const consoleErrors = [];
const pageErrors = [];
const browser = await chromium.launch({
  executablePath: CHROME,
  headless: true,
  args: ['--use-gl=angle', '--use-angle=d3d11', '--enable-webgl', '--ignore-gpu-blocklist', '--no-sandbox', '--disable-dev-shm-usage'],
});
const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
const page = await context.newPage();
page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
page.on('pageerror', (e) => pageErrors.push(String(e)));

await page.goto(URL, { waitUntil: 'networkidle' });
await page.waitForFunction(() => window.__EYE_VIEWER__ && window.__EYE_VIEWER__.isReady(), { timeout: 60000 });
await waitFrames(page, 18);

await page.evaluate(() => { window.__EYE_VIEWER__.setAutoRotate(false); window.__EYE_VIEWER__.resetDetachments?.(); window.__EYE_VIEWER__.setPreset('front'); });
await waitFrames(page, 16);
const restBuf = await page.screenshot({ path: path.join(VAL_DIR, 'v71_01_rest.png') });

await page.evaluate(() => { window.__EYE_VIEWER__.triggerDetachment?.(false, 0); window.__EYE_VIEWER__.triggerDetachment?.(false, 1); window.__EYE_VIEWER__.triggerDetachment?.(true, 1); });
await page.waitForTimeout(1900);
await waitFrames(page, 12);
const flightStats = await page.evaluate(() => window.__EYE_VIEWER__.getStats());
const flightBuf = await page.screenshot({ path: path.join(VAL_DIR, 'v71_02_detaching_flight.png') });

await page.waitForTimeout(2100);
await waitFrames(page, 12);
const dissStats = await page.evaluate(() => window.__EYE_VIEWER__.getStats());
await page.screenshot({ path: path.join(VAL_DIR, 'v71_03_dissolving_motes.png') });

await page.evaluate(() => { window.__EYE_VIEWER__.resetDetachments?.(); });
await waitFrames(page, 14);
const resetBuf = await page.screenshot({ path: path.join(VAL_DIR, 'v71_04_reversible_reset.png') });
const resetStats = await page.evaluate(() => window.__EYE_VIEWER__.getStats());

await context.close();
await browser.close();

const rep = {
  flightStats, dissStats, resetStats,
  consoleErrors, pageErrors,
  flightChangedFromRest: !restBuf.equals(flightBuf),
};
fs.writeFileSync(path.join(VAL_DIR, 'v71_webgl_report.json'), JSON.stringify(rep, null, 2));
console.log(JSON.stringify(rep));
