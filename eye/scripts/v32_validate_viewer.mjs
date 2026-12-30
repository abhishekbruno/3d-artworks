import { chromium } from 'file:///D:/3d-artworks/eye/viewer/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import path from 'node:path';

const URL = 'http://127.0.0.1:8080';
const VAL_DIR = 'D:\\3d-artworks\\eye\\09_VALIDATION\\v33_viewer';
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
fs.mkdirSync(VAL_DIR, { recursive: true });

async function waitFrames(page, n = 10) {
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

const stats = await page.evaluate(() => window.__EYE_VIEWER__.getStats());
const uiCheck = await page.evaluate(() => ({
  imgCount: document.querySelectorAll('img').length,
  tableCount: document.querySelectorAll('table').length,
  buttonTexts: [...document.querySelectorAll('button')].map(b => b.textContent.trim()),
}));

await page.evaluate(() => { window.__EYE_VIEWER__.setAutoRotate(false); window.__EYE_VIEWER__.setWindStrength(0.0); window.__EYE_VIEWER__.setPreset('front'); });
await waitFrames(page, 16);
const calmBuf = await page.screenshot({ path: path.join(VAL_DIR, 'webgl_calm_front.png') });

await page.evaluate(() => { window.__EYE_VIEWER__.setWindStrength(1.2); });
await waitFrames(page, 10);
await page.waitForTimeout(1600);
await waitFrames(page, 8);
const windBuf = await page.screenshot({ path: path.join(VAL_DIR, 'webgl_wind_front.png') });

for (const [preset, file] of [
  ['threeQuarter', 'webgl_three_quarter.png'],
  ['side', 'webgl_side.png'],
  ['rear', 'webgl_rear.png'],
  ['macro', 'webgl_macro.png'],
  ['floor', 'webgl_floor.png'],
]) {
  await page.evaluate((p) => window.__EYE_VIEWER__.setPreset(p), preset);
  await waitFrames(page, 16);
  await page.screenshot({ path: path.join(VAL_DIR, file) });
}

await context.close();
await browser.close();

const rep = { stats, uiCheck, consoleErrors, pageErrors, motionBufferIdentical: calmBuf.equals(windBuf) };
fs.writeFileSync(path.join(VAL_DIR, 'v32_webgl_report.json'), JSON.stringify(rep, null, 2));
console.log(JSON.stringify(rep));
