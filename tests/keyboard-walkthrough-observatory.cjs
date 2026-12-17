// Chromium flags for headless WebGL, recorded on the PP-WEB3D web probe: every set tried (none, --use-angle=swiftshader,
// --enable-unsafe-swiftshader, both) returned a webgl2 context; the explicit software-GL pair keeps CI independent of a GPU.
const CHROMIUM_ARGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
/**
 * Keyboard walkthrough of the Observatory (/observatory/index.html).
 * Usage: PLAYWRIGHT_MODULE=/path/to/playwright.js node tests/keyboard-walkthrough-observatory.cjs [base-url]
 * Serve first: python3 -m http.server 8765 --bind 127.0.0.1 --directory site
 *
 * The 3D half runs only when an independent webgl2 probe (an unattached canvas) succeeds; if it does, the page
 * falling back to "no 3D" is a FAILURE. The no-WebGL fallback half (getContext stubbed to null) always runs.
 */
let chromium;
try {
  ({ chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright'));
} catch (err) {
  console.error('Set PLAYWRIGHT_MODULE to a Playwright installation; require("playwright") failed.');
  throw err;
}

const BASE = process.argv[2] || 'http://127.0.0.1:8765';
const ORIGIN = new URL(BASE).origin;
const URL_PAGE = `${BASE}/observatory/index.html`;
const NO_WEBGL = '3D view is not available in this browser. The pictures and text above cover the same stops.';
const failures = [];
const fail = (m) => { failures.push(m); console.error(`FAIL ${m}`); };
const check = (cond, m) => { if (!cond) fail(m); };
const isHeavy = (u) => /\/vendor\/three\//.test(u) || /\.glb(\?|$)/.test(u);
const near = (a, b, eps) => Math.abs(a - b) <= eps;
const vecNear = (a, b, eps) => !!a && !!b && a.length === 3 && b.length === 3 && a.every((x, i) => near(x, b[i], eps));

async function newPage(browser, { reduced = false, init, allowFailedLoads = false } = {}) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: reduced ? 'reduce' : 'no-preference' });
  if (init) await context.addInitScript(init);
  const page = await context.newPage();
  const log = { errors: [], requests: [] };
  page.on('pageerror', (e) => log.errors.push(`pageerror: ${e}`));
  page.on('console', (m) => {
    if (m.type() !== 'error') return;
    if (m.location().url.endsWith('/favicon.ico')) return;
    if (allowFailedLoads && m.text().includes('Failed to load resource')) return;
    log.errors.push(`console: ${m.text()}`);
  });
  page.on('response', (r) => { if (r.status() >= 400 && !r.url().endsWith('/favicon.ico')) log.errors.push(`HTTP ${r.status()} ${r.url()}`); });
  page.on('request', (r) => log.requests.push(r.url()));
  return { context, page, log };
}

const active = (page) => page.evaluate(() => document.activeElement && document.activeElement.id);
async function tabTo(page, id, key = 'Tab', max = 60) {
  for (let i = 0; i < max; i += 1) {
    if ((await active(page)) === id) return true;
    await page.keyboard.press(key);
  }
  return (await active(page)) === id;
}
const stops = (page) => page.evaluate(() => Array.from(document.querySelectorAll('#obs-stops > li')).map((li) => {
  const [p, t] = li.dataset.camera.split(';').map((x) => x.split(',').map(Number));
  return { title: li.querySelector('h2').textContent.trim(), pos: p, target: t };
}));
const cam = (page) => page.evaluate(() => window.__obsCamera || null);
const status = (page) => page.locator('#obs-status').innerText();
const dist = (c, t) => Math.hypot(c[0] - t[0], c[1] - t[1], c[2] - t[2]);
const ready = (page, t = 15000) => page.waitForFunction(() => {
  const s = document.getElementById('obs-stage');
  return !s.hidden && s.dataset.state === 'ready';
}, null, { timeout: t });
const atPose = (page, pos) => page.waitForFunction((p) => {
  const c = window.__obsCamera;
  return !!c && c.every((x, i) => Math.abs(x - p[i]) < 1e-4);
}, pos, { timeout: 5000 });
const changed = (page, before) => page.waitForFunction((b) => JSON.stringify(window.__obsCamera) !== b, JSON.stringify(before), { timeout: 5000 });
const frame = (page) => page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
const openByKeyboard = async (page) => { check(await tabTo(page, 'obs-explore'), 'explore not reachable with Tab'); await page.keyboard.press('Enter'); };

async function webglProbe(browser) {
  const { context, page } = await newPage(browser);
  await page.goto(URL_PAGE, { waitUntil: 'domcontentloaded' });
  const ok = await page.evaluate(() => { try { return !!document.createElement('canvas').getContext('webgl2'); } catch (e) { return false; } });
  await context.close();
  return ok;
}

async function threeHalf(browser) {
  const { context, page, log } = await newPage(browser);
  await page.goto(URL_PAGE, { waitUntil: 'networkidle' });
  const S = await stops(page);
  check(S.length >= 3, 'fewer than 3 stops on the page');
  check(log.requests.filter(isHeavy).length === 0, `three.js/GLB requested before pressing Explore: ${log.requests.filter(isHeavy)}`);
  check(await page.locator('#obs-stage').isHidden(), '#obs-stage should start hidden');
  const seen = log.requests.length;
  await openByKeyboard(page);
  try { await ready(page); } catch (e) {
    fail(`WebGL2 probe succeeded but 3D never became ready; status="${await status(page)}"`);
    await context.close();
    return;
  }
  const after = log.requests.slice(seen);
  check(after.every((u) => u.startsWith('data:') || u.startsWith('blob:') || new URL(u).origin === ORIGIN), `non-same-origin request after Explore: ${after.filter((u) => !u.startsWith(ORIGIN))}`);
  check(after.some((u) => /\/vendor\/three\/build\/three\.module\.js/.test(u)) && after.some((u) => /\.glb$/.test(u)), 'vendor three.js and a GLB were not fetched after Explore');
  check(!(await status(page)).includes('not available'), 'status shows the no-3D message although WebGL2 works');
  check((await status(page)) === `Stop 1 of ${S.length}: ${S[0].title}`, `bad status on open: ${await status(page)}`);
  check(await page.locator('#obs-prev').isDisabled(), 'Previous stop must be disabled on stop 1');
  check(await atPose(page, S[0].pos).then(() => true, () => false), 'camera not at stop 1 pose');
  check(await page.evaluate(() => document.getElementById('obs-canvas').getAttribute('aria-hidden')) === 'true', 'canvas must be aria-hidden');

  // Tab order after Explore: Next, Rotate left, Rotate right, Zoom in, Zoom out, Reset, Close (Previous is disabled).
  const order = [];
  for (let i = 0; i < 7; i += 1) { await page.keyboard.press('Tab'); order.push(await active(page)); }
  check(order.join() === 'obs-next,obs-left,obs-right,obs-in,obs-out,obs-reset,obs-close', `tab order was ${order}`);
  for (let i = 0; i < 6; i += 1) await page.keyboard.press('Shift+Tab'); // back on Next stop

  // Next stop (Enter): status changes, camera travels to stop 2.
  await page.keyboard.press('Enter');
  check((await status(page)) === `Stop 2 of ${S.length}: ${S[1].title}`, `status after Next: ${await status(page)}`);
  await ready(page);
  await atPose(page, S[1].pos).catch(() => fail('camera did not reach stop 2'));
  const base = dist(S[1].pos, S[1].target);

  // Rotate left / right: 15 degrees about the target, distance and height unchanged.
  const c0 = await cam(page);
  await tabTo(page, 'obs-left'); await page.keyboard.press('Enter');
  await changed(page, c0);
  const c1 = await cam(page);
  const ang = (c, t) => Math.atan2(c[0] - t[0], c[2] - t[2]);
  let d = Math.abs(ang(c1, S[1].target) - ang(c0, S[1].target)) * 180 / Math.PI;
  check(near(d, 15, 0.05), `rotate left turned ${d} degrees, expected 15`);
  check(near(dist(c1, S[1].target), base, 1e-6) && near(c1[1], c0[1], 1e-6), 'rotate changed distance or height');
  await tabTo(page, 'obs-right'); await page.keyboard.press('Enter');
  await changed(page, c1);
  check(vecNear(await cam(page), c0, 1e-5), 'rotate right did not undo rotate left');

  // Zoom in / out: distance times 1/1.2 and 1.2.
  await tabTo(page, 'obs-in'); await page.keyboard.press('Enter');
  await changed(page, c0);
  const z1 = await cam(page);
  check(near(dist(z1, S[1].target) / base, 1 / 1.2, 0.002), `zoom in ratio ${dist(z1, S[1].target) / base}`);
  await tabTo(page, 'obs-out'); await page.keyboard.press('Enter');
  await changed(page, z1);
  check(near(dist(await cam(page), S[1].target) / base, 1, 0.002), 'zoom out did not undo zoom in');
  // Zoom limits: 0.5x and 3x of the stop's starting distance.
  await page.evaluate(() => { for (let i = 0; i < 12; i += 1) document.getElementById('obs-in').click(); });
  await frame(page);
  check(near(dist(await cam(page), S[1].target) / base, 0.5, 0.002), `zoom-in limit ${dist(await cam(page), S[1].target) / base}`);
  await page.evaluate(() => { for (let i = 0; i < 20; i += 1) document.getElementById('obs-out').click(); });
  await frame(page);
  check(near(dist(await cam(page), S[1].target) / base, 3, 0.005), `zoom-out limit ${dist(await cam(page), S[1].target) / base}`);

  // Reset view restores the stop camera.
  await tabTo(page, 'obs-reset'); await page.keyboard.press('Enter');
  await atPose(page, S[1].pos).catch(() => fail('Reset view did not restore the stop camera'));

  // Previous stop with Shift+Tab then Enter; at the first stop the button disables and focus must not be lost.
  check(await tabTo(page, 'obs-prev', 'Shift+Tab'), 'Previous stop not reachable with Shift+Tab');
  await page.keyboard.press('Enter');
  check((await status(page)) === `Stop 1 of ${S.length}: ${S[0].title}`, `status after Previous: ${await status(page)}`);
  check((await active(page)) === 'obs-next', `focus after Previous disabled itself: ${await active(page)}`);
  for (let n = 1; n < S.length; n += 1) {
    await page.keyboard.press('Enter');
    check((await status(page)) === `Stop ${n + 1} of ${S.length}: ${S[n].title}`, `status at stop ${n + 1}: ${await status(page)}`);
  }
  check(await page.locator('#obs-next').isDisabled(), 'Next stop must be disabled on the last stop');
  check((await active(page)) === 'obs-prev', `focus after Next disabled itself: ${await active(page)}`);
  await ready(page);

  // Close with Enter: stage hidden, renderer disposed (test hook cleared), focus on Explore.
  check(await tabTo(page, 'obs-close'), 'Close 3D view not reachable with Tab');
  await page.keyboard.press('Enter');
  check(await page.locator('#obs-stage').isHidden(), 'stage still visible after Close');
  check((await active(page)) === 'obs-explore', `focus after Close: ${await active(page)}`);
  check((await cam(page)) === null, '__obsCamera should be cleared after Close');
  check((await status(page)) === '3D view closed.', `status after Close: ${await status(page)}`);

  // Rapid / repeated open-close, including Close during load, then rapid stop changes.
  await page.evaluate(() => {
    const $ = (id) => document.getElementById(id);
    for (let i = 0; i < 10; i += 1) { $('obs-explore').click(); $('obs-close').click(); }
  });
  await page.waitForTimeout(1500);
  check(await page.locator('#obs-stage').isHidden(), 'a stale load re-opened the stage after Close');
  check(await page.evaluate(() => !document.getElementById('obs-stage').dataset.state), 'stale load left a state flag');
  await page.evaluate(() => document.getElementById('obs-explore').click());
  await ready(page);
  await page.evaluate(() => { // next, prev, next, next, prev => stop 2 of 3; older loads must be discarded
    for (const id of ['obs-next', 'obs-prev', 'obs-next', 'obs-next', 'obs-prev']) document.getElementById(id).click();
  });
  await ready(page);
  await page.waitForTimeout(500);
  check((await status(page)) === `Stop 2 of ${S.length}: ${S[1].title}`, `after rapid stop changes: ${await status(page)}`);
  await atPose(page, S[1].pos).catch(() => fail('camera not at the final rapid stop'));
  check(log.errors.length === 0, `errors during walkthrough: ${log.errors.join(' | ')}`);
  await context.close();

  await reducedMotionHalf(browser, S);
  await failureHalves(browser, S);
}

async function reducedMotionHalf(browser, S) {
  const { context, page, log } = await newPage(browser, { reduced: true });
  await page.goto(URL_PAGE, { waitUntil: 'networkidle' });
  await openByKeyboard(page);
  await ready(page);
  await tabTo(page, 'obs-next'); await page.keyboard.press('Enter');
  await frame(page);
  const c = await cam(page);
  check(vecNear(c, S[1].pos, 1e-6), `reduced motion: __obsCamera ${c} is not the stop 2 position ${S[1].pos} one frame after Next`);
  await ready(page);
  await tabTo(page, 'obs-prev'); await page.keyboard.press('Enter');
  await frame(page);
  check(vecNear(await cam(page), S[0].pos, 1e-6), 'reduced motion: Previous did not cut to stop 1');
  check(log.errors.length === 0, `reduced-motion errors: ${log.errors.join(' | ')}`);
  await context.close();
}

async function failureHalves(browser, S) {
  // GLB fetch fails -> fallback message, stage hidden, posters/text stay, focus on Explore.
  let r = await newPage(browser, { allowFailedLoads: true });
  await r.page.route('**/*.glb', (route) => route.abort());
  await r.page.goto(URL_PAGE, { waitUntil: 'networkidle' });
  await openByKeyboard(r.page);
  await r.page.waitForFunction(() => document.getElementById('obs-stage').hidden, null, { timeout: 15000 }).catch(() => fail('GLB failure: stage never hid'));
  check((await status(r.page)).includes('could not be loaded'), `GLB failure message: ${await status(r.page)}`);
  check((await active(r.page)) === 'obs-explore', 'GLB failure: focus not returned to Explore');
  check(await r.page.locator('#obs-stops img').first().isVisible(), 'GLB failure: posters hidden');
  check(r.log.errors.length === 0, `GLB failure errors: ${r.log.errors.join(' | ')}`);
  await r.context.close();
  // Viewer import fails -> same contract.
  r = await newPage(browser, { allowFailedLoads: true });
  await r.page.route('**/vendor/three/build/three.module.js', (route) => route.abort());
  await r.page.goto(URL_PAGE, { waitUntil: 'networkidle' });
  await openByKeyboard(r.page);
  await r.page.waitForFunction(() => document.getElementById('obs-stage').hidden && document.getElementById('obs-status').textContent.length > 0, null, { timeout: 15000 }).catch(() => fail('import failure: stage never hid'));
  check((await status(r.page)).includes('could not be loaded'), `import failure message: ${await status(r.page)}`);
  check((await active(r.page)) === 'obs-explore', 'import failure: focus not returned to Explore');
  check(r.log.errors.length === 0, `import failure errors: ${r.log.errors.join(' | ')}`);
  await r.context.close();
  // WebGL context loss while viewing -> same contract.
  r = await newPage(browser);
  await r.page.goto(URL_PAGE, { waitUntil: 'networkidle' });
  await openByKeyboard(r.page);
  await ready(r.page);
  await r.page.evaluate(() => document.getElementById('obs-canvas').getContext('webgl2').getExtension('WEBGL_lose_context').loseContext());
  await r.page.waitForFunction(() => document.getElementById('obs-stage').hidden, null, { timeout: 10000 }).catch(() => fail('context loss: stage never hid'));
  check((await status(r.page)).includes('graphics hardware'), `context-loss message: ${await status(r.page)}`);
  check((await active(r.page)) === 'obs-explore', 'context loss: focus not returned to Explore');
  check((await cam(r.page)) === null, 'context loss: __obsCamera not cleared');
  check(r.log.errors.length === 0, `context-loss errors: ${r.log.errors.join(' | ')}`);
  await r.context.close();
}

async function noWebGLHalf(browser) {
  const stub = 'HTMLCanvasElement.prototype.getContext = function () { return null; };';
  const { context, page, log } = await newPage(browser, { init: stub });
  await page.goto(URL_PAGE, { waitUntil: 'networkidle' });
  await openByKeyboard(page);
  await page.waitForTimeout(300);
  check((await status(page)) === NO_WEBGL, `no-WebGL status: ${await status(page)}`);
  check(await page.locator('#obs-stage').isHidden(), 'no-WebGL: stage must stay hidden');
  check(log.requests.filter(isHeavy).length === 0, 'no-WebGL: vendor three.js/GLB must never be requested');
  check(await page.locator('#obs-status').isVisible(), 'no-WebGL: status must be visible');
  const shown = await page.evaluate(() => Array.from(document.querySelectorAll('#obs-stops li')).map((li) => {
    const img = li.querySelector('img'); const r = li.getBoundingClientRect();
    return { w: r.width, h: r.height, img: img.complete && img.naturalWidth > 0, text: li.querySelector('p').textContent.length > 40 };
  }));
  check(shown.length >= 3 && shown.every((s) => s.w > 0 && s.h > 0 && s.img && s.text), `no-WebGL: posters/text not all visible ${JSON.stringify(shown)}`);
  check(!(await page.locator('#obs-explore').isDisabled()), 'no-WebGL: Explore should stay usable');
  check(log.errors.length === 0, `no-WebGL errors: ${log.errors.join(' | ')}`);
  await context.close();
}

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || (require('fs').existsSync('/usr/sbin/chromium') ? '/usr/sbin/chromium' : undefined),
    headless: true, timeout: 30000, args: ['--no-sandbox', '--disable-dev-shm-usage'].concat(CHROMIUM_ARGS),
  });
  const webgl = await webglProbe(browser);
  console.log(`independent webgl2 probe: ${webgl}`);
  if (webgl) await threeHalf(browser);
  else console.log('3D half skipped: no WebGL');
  await noWebGLHalf(browser);
  await browser.close();
  if (failures.length) { console.error(`FAIL: ${failures.length} problem(s)`); process.exit(1); }
  console.log(`PASS observatory walkthrough (${webgl ? '3D + fallback' : 'fallback only'})`);
})().catch((e) => { console.error(e); process.exit(1); });
