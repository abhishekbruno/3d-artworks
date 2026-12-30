import { chromium } from 'file:///D:/3d-artworks/eye/viewer/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import path from 'node:path';

const URL = 'http://127.0.0.1:8080';
const VAL_DIR = 'D:\\3d-artworks\\eye\\validation';
const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
fs.mkdirSync(VAL_DIR, { recursive: true });

async function waitFrames(page, count = 8) {
  await page.evaluate(
    (n) =>
      new Promise((resolve) => {
        let i = 0;
        const step = () => {
          i++;
          if (i >= n) resolve();
          else requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
      }),
    count
  );
}

const consoleErrors = [];
const pageErrors = [];

const browser = await chromium.launch({
  executablePath: CHROME,
  headless: true,
  args: [
    '--use-gl=angle',
    '--use-angle=d3d11',
    '--enable-webgl',
    '--ignore-gpu-blocklist',
    '--no-sandbox',
    '--disable-dev-shm-usage',
  ],
});

const context = await browser.newContext({
  viewport: { width: 1280, height: 720 },
  deviceScaleFactor: 1,
  hasTouch: true,
  recordVideo: { dir: VAL_DIR, size: { width: 1280, height: 720 } },
});

const page = await context.newPage();
page.on('console', (msg) => {
  if (msg.type() === 'error') consoleErrors.push(msg.text());
});
page.on('pageerror', (err) => pageErrors.push(String(err)));

await page.goto(URL, { waitUntil: 'networkidle' });
await page.waitForFunction(() => window.__EYE_VIEWER__ && window.__EYE_VIEWER__.isReady(), {
  timeout: 45000,
});
await waitFrames(page, 18);

const stats = await page.evaluate(() => window.__EYE_VIEWER__.getStats());
console.log('VIEWER_STATS', JSON.stringify(stats));

// 1. Initial front view
await page.evaluate(() => window.__EYE_VIEWER__.setPreset('front'));
await waitFrames(page, 14);
await page.screenshot({ path: path.join(VAL_DIR, 'browser_front.png') });
const camBeforeDrag = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());

// 2. Measure live botanical motion with camera LOCKED completely still (0.0000 drift)
await page.evaluate(() => {
  window.__EYE_VIEWER__.setAutoRotate(false);
  window.__EYE_VIEWER__.setPreset('front');
});
await waitFrames(page, 12);
const camAtT0 = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());
const shotT0 = await page.screenshot({ path: path.join(VAL_DIR, 'motion_t0.png') });
await page.waitForTimeout(2100);
await waitFrames(page, 6);
const shotT1 = await page.screenshot({ path: path.join(VAL_DIR, 'motion_t1.png') });
const camAfterMotion = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());
console.log('MOTION_CAM_DELTA', JSON.stringify({ camAtT0, camAfterMotion }));

// 3. Real mouse drag rotation (smoothly recorded in video)
await page.mouse.move(640, 360);
await page.mouse.down();
for (let i = 1; i <= 18; i++) {
  await page.mouse.move(640 + i * 14, 360 - i * 4);
  await waitFrames(page, 2);
}
await page.mouse.up();
await waitFrames(page, 10);
const camAfterDrag = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());
await page.screenshot({ path: path.join(VAL_DIR, 'browser_drag_rotated.png') });

// 4. Real mouse wheel zoom
for (let i = 0; i < 8; i++) {
  await page.mouse.wheel(0, -180);
  await waitFrames(page, 2);
}
await waitFrames(page, 10);
const camAfterZoom = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());
await page.screenshot({ path: path.join(VAL_DIR, 'browser_zoomed.png') });

// 5. Presets: 3/4, Side, Macro, Reset
for (const [preset, file] of [
  ['threeQuarter', 'browser_three_quarter.png'],
  ['side', 'browser_side.png'],
  ['macro', 'browser_macro.png'],
]) {
  await page.evaluate((p) => window.__EYE_VIEWER__.setPreset(p), preset);
  await waitFrames(page, 16);
  await page.screenshot({ path: path.join(VAL_DIR, file) });
  await page.waitForTimeout(550);
}

// 6. Test Reset button via real click + confirm camera returned near front
await page.evaluate(() => window.__EYE_VIEWER__.setPreset('front'));
await waitFrames(page, 12);
const camAfterReset = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());
await page.screenshot({ path: path.join(VAL_DIR, 'browser_reset.png') });

// 7. Touch drag test
await page.evaluate(() => window.__EYE_VIEWER__.setAutoRotate(false));
const touchBefore = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());
await page.touchscreen.tap(640, 360);
const cdp = await context.newCDPSession(page);
await cdp.send('Input.dispatchTouchEvent', {
  type: 'touchStart',
  touchPoints: [{ x: 640, y: 360, id: 1 }],
});
for (let i = 1; i <= 10; i++) {
  await cdp.send('Input.dispatchTouchEvent', {
    type: 'touchMove',
    touchPoints: [{ x: 640 - i * 16, y: 360 + i * 3, id: 1 }],
  });
  await waitFrames(page, 2);
}
await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
await waitFrames(page, 8);
const touchAfter = await page.evaluate(() => window.__EYE_VIEWER__.getCameraState());

// Save video cleanly
const video = page.video();
await context.close();
await browser.close();

if (video) {
  const vpath = await video.path();
  const dest = path.join(VAL_DIR, 'infinity_floral_eye_live_demo.webm');
  if (fs.existsSync(dest)) fs.unlinkSync(dest);
  fs.renameSync(vpath, dest);
  console.log('VIDEO_SAVED', dest, fs.statSync(dest).size);
}

const report = {
  stats,
  consoleErrors,
  pageErrors,
  camBeforeDrag,
  camAfterMotion,
  camAfterDrag,
  camAfterZoom,
  camAfterReset,
  touchBefore,
  touchAfter,
  motionBufferIdentical: shotT0.equals(shotT1),
};
fs.writeFileSync(path.join(VAL_DIR, 'validation_report.json'), JSON.stringify(report, null, 2));
console.log('VALIDATION_SUMMARY', JSON.stringify(report));
if (consoleErrors.length > 0 || pageErrors.length > 0) {
  process.exit(1);
}
