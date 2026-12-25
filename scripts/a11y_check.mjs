// Accessibility checks for index.html in headless Chromium. Needs Playwright with its Chromium
// (preinstalled in cloud sessions; elsewhere `npm i -g playwright && npx playwright install chromium`).
// Run from the repo root: node scripts/a11y_check.mjs [site-dir]. Exits 1 on any failure.
//  - Tab and Shift+Tab reach every control and wrap around, and the focused control is never
//    entirely hidden under the sticky header or the mobile action bar (WCAG 2.2 SC 2.4.11).
//  - Button focus rings have 3:1 contrast with the background they are drawn on (SC 1.4.11).
//  - All content sits in landmarks, every article has a heading, and no SVG is exposed to
//    assistive tech without a name.
//  - Hero text keeps 4.5:1 (3:1 if large) against the lightest pixel of the photo behind it (SC 1.4.3).
//  - Nothing scrolls sideways (SC 1.4.10), and every mobile bar button is on screen, label whole.
// Off-site requests (the Google map) get a stub page with a link at its top and bottom, standing
// in for the embed's own controls, so the check runs offline. The map is loaded before each walk.
import { createRequire } from 'node:module';
import { execSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(process.argv[2] || path.join(path.dirname(fileURLToPath(import.meta.url)), '..'));
let pw;
try { pw = createRequire(import.meta.url)('playwright'); }
catch { pw = createRequire(path.join(execSync('npm root -g', { encoding: 'utf8' }).trim(), 'x.js'))('playwright'); }

const STUB = '<!doctype html><body style="margin:0;height:100vh;display:flex;flex-direction:column;justify-content:space-between"><a href="#">Map control</a><a href="#">Map control</a></body>';
const types = { '.html': 'text/html', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.xml': 'application/xml' };
const server = http.createServer((req, res) => {
  const file = path.join(root, decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/\/$/, '/index.html'));
  fs.readFile(file.startsWith(root + path.sep) ? file : root, (err, body) => {
    res.writeHead(err ? 404 : 200, { 'content-type': types[path.extname(file)] || 'application/octet-stream' });
    res.end(err ? '' : body);
  });
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/`;
const browser = await pw.chromium.launch();
let failed = 0;
const fail = msg => { failed++; console.log('FAIL ' + msg); };

async function open(width, height) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
  await ctx.route(u => !u.href.startsWith(base), r => r.fulfill({ contentType: 'text/html', body: STUB }));
  const page = await ctx.newPage();
  await page.goto(base, { waitUntil: 'load' });
  // Load the lazy map now, so focus never reaches it before it has content to focus.
  await page.evaluate(() => document.querySelectorAll('iframe').forEach(f => { f.loading = 'eager'; }));
  await Promise.all(page.mainFrame().childFrames().map(f => f.waitForURL(u => u.href !== 'about:blank')));
  return page;
}

// Worst contrast between CSS colour `color` and the pixels of PNG `under`. With `over` (the same
// area with a focus ring drawn), only the pixels the ring paints count. Returns { worst, counted }.
const worstContrast = (page, color, under, over) => page.evaluate(async ({ color, shots }) => {
  const [b, a] = await Promise.all(shots.map(async b64 => {
    const img = new Image();
    img.src = 'data:image/png;base64,' + b64;
    await img.decode();
    const c = document.createElement('canvas');
    c.width = img.width; c.height = img.height;
    const g = c.getContext('2d');
    g.drawImage(img, 0, 0);
    return g.getImageData(0, 0, c.width, c.height).data;
  }));
  const lin = v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  const lum = (d, i) => 0.2126 * lin(d[i]) + 0.7152 * lin(d[i + 1]) + 0.0722 * lin(d[i + 2]);
  const t = lum(color, 0);
  let worst = Infinity, counted = 0;
  for (let i = 0; i < b.length; i += 4) {
    if (a && Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) <= 6) continue;
    const l = lum(b, i);
    counted++;
    worst = Math.min(worst, (Math.max(t, l) + 0.05) / (Math.min(t, l) + 0.05));
  }
  return { worst, counted };
}, { color: color.match(/[\d.]+/g).slice(0, 3).map(Number), shots: [under, over].filter(Boolean).map(s => s.toString('base64')) });

// The focused element, and how many points on a grid over it (rows 4 px apart) show it on top.
const focused = () => {
  const a = document.activeElement;
  if (!a || a === document.body) return null;
  const r = a.getBoundingClientRect(), cs = getComputedStyle(a);
  let shown = 0;
  for (let y = Math.max(0, r.top) + 1; y < Math.min(innerHeight, r.bottom) - 1; y += 4) {
    for (let i = 1; i < 8; i++) {
      const top = document.elementFromPoint(r.left + r.width * i / 8, y);
      if (top && a.contains(top)) shown++;
    }
  }
  return {
    key: [...document.querySelectorAll('*')].indexOf(a),
    label: (a.textContent || a.title || a.tagName).trim().replace(/\s+/g, ' ').slice(0, 40),
    shown,
    ring: cs.outlineStyle === 'solid' && { color: cs.outlineColor, reach: parseFloat(cs.outlineOffset) + parseFloat(cs.outlineWidth), box: [r.left, r.top, r.width, r.height] },
  };
};

// Shoot the ring area with and without the outline; compare the ring with what it is drawn on.
async function ringContrast(page, { color, reach, box: [x, y, w, h] }) {
  const vp = page.viewportSize();
  const x0 = Math.max(0, Math.floor(x - reach - 1)), y0 = Math.max(0, Math.floor(y - reach - 1));
  const clip = { x: x0, y: y0, width: Math.min(vp.width, Math.ceil(x + w + reach + 1)) - x0, height: Math.min(vp.height, Math.ceil(y + h + reach + 1)) - y0 };
  const over = await page.screenshot({ clip });
  await page.evaluate(() => document.activeElement.style.setProperty('outline-color', 'transparent', 'important'));
  const under = await page.screenshot({ clip });
  await page.evaluate(() => document.activeElement.style.removeProperty('outline-color'));
  return worstContrast(page, color, under, over);
}

for (const [w, h] of [[1280, 700], [768, 700], [390, 700], [320, 640]]) {
  for (const key of ['Tab', 'Shift+Tab']) {
    const page = await open(w, h);
    const stops = new Set();
    let first, wrapped = false, lowest = Infinity;
    for (let n = 0; n < 80 && !wrapped; n++) {
      await page.keyboard.press(key);
      const f = await page.evaluate(focused);
      if (!f) continue; // focus is on the browser itself between laps
      if (first === undefined) first = f.key;
      else if (f.key === first) { wrapped = true; continue; }
      stops.add(f.key);
      const where = `${w}x${h} ${key} "${f.label}"`;
      if (!f.shown) { fail(`${where}: entirely hidden when focused`); continue; }
      if (!f.ring) continue;
      const { worst, counted } = await ringContrast(page, f.ring);
      if (!counted) fail(`${where}: focus ring not visible`);
      else if (worst < 3) fail(`${where}: focus ring is ${worst.toFixed(2)}:1 against its background (needs 3:1)`);
      else lowest = Math.min(lowest, worst);
    }
    if (!wrapped) fail(`${w}x${h} ${key}: focus never returned to the first control`);
    console.log(`${w}x${h} ${key}: ${stops.size} focus stops` + (lowest < Infinity ? `, focus rings at least ${lowest.toFixed(2)}:1` : ''));
    await page.context().close();
  }
}

// Rendered content outside landmarks (as axe's "region" rule; skip link allowed), articles
// without a heading, and SVGs exposed to assistive tech without a name.
const structure = () => {
  const skip = 'header, nav, main, footer, aside, [role=banner], [role=navigation], [role=main], [role=contentinfo], [role=complementary], [role=region], [role=search], a.skip, [aria-hidden="true"], script';
  const outside = [...document.body.querySelectorAll('*')].filter(el => !el.closest(skip) && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden');
  const name = el => el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().replace(/\s+/g, '.') : '');
  return {
    outside: outside.filter(el => !outside.includes(el.parentElement)).map(name),
    noHeading: [...document.querySelectorAll('article')].filter(a => !a.querySelector('h2, h3, h4, h5, h6')).map(a => a.textContent.trim().replace(/\s+/g, ' ').slice(0, 30)),
    unnamedSvg: [...document.querySelectorAll('svg')].filter(s => !s.closest('[aria-hidden="true"]') && !s.hasAttribute('aria-label') && !s.hasAttribute('aria-labelledby') && !s.querySelector('title')).length,
  };
};

// How far the page scrolls sideways (SC 1.4.10), and the mobile bar links that stick out of the
// viewport or cut their label: the bar is fixed, so its overflow never makes the page scroll.
const fit = () => ({
  overflow: document.documentElement.scrollWidth - innerWidth,
  cut: [...document.querySelectorAll('.mbar a')].filter(a => {
    const r = a.getBoundingClientRect();
    return r.width && (r.left < 0 || r.right > innerWidth || a.scrollWidth > a.clientWidth);
  }).map(a => a.textContent.trim()),
});

// Hero text boxes measured first; then the text, icons, logo and bars are hidden so the
// screenshot of each box is just the photo and gradient behind it.
async function heroContrast(page, w) {
  const photo = await page.evaluate(async () => {
    const url = getComputedStyle(document.querySelector('.hero')).backgroundImage.match(/url\("?([^")]+)"?\)/)?.[1];
    const img = new Image();
    img.src = url;
    return img.decode().then(() => url.split('/').pop(), () => null);
  });
  if (!photo) { fail(`${w}px: the hero photo did not load`); return 'hero photo missing'; }
  const boxes = await page.evaluate(() => [...document.querySelectorAll('.hero h1, .hero .lead, .hero .btn-ghost, .hero ul.quick li')].map(e => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e), size = parseFloat(cs.fontSize);
    return { label: e.textContent.trim().slice(0, 30), color: cs.color, large: size >= 24 || (+cs.fontWeight >= 700 && size >= 18.66), clip: { x: r.left, y: r.top + scrollY, width: r.width, height: r.height } };
  }));
  await page.addStyleTag({ content: '.hero *{color:transparent!important;border-color:transparent!important} .hero svg, .hero img, header.top, .mbar{visibility:hidden!important}' });
  let lowest = Infinity;
  for (const b of boxes) {
    const { worst } = await worstContrast(page, b.color, await page.screenshot({ clip: b.clip, fullPage: true }));
    const need = b.large ? 3 : 4.5;
    if (worst < need) fail(`${w}px hero "${b.label}": ${worst.toFixed(2)}:1 at its lightest background pixel (needs ${need}:1)`);
    lowest = Math.min(lowest, worst);
  }
  return `hero text over ${photo} at least ${lowest.toFixed(2)}:1`;
}

for (const w of [1280, 1024, 821, 820, 390, 320]) {
  const page = await open(w, 900);
  const s = await page.evaluate(structure);
  if (s.outside.length) fail(`${w}px: content outside any landmark: ${s.outside.join(', ')}`);
  if (s.noHeading.length) fail(`${w}px: ${s.noHeading.length} article(s) without a heading: ${s.noHeading.join(' | ')}`);
  if (s.unnamedSvg) fail(`${w}px: ${s.unnamedSvg} SVG(s) exposed without a name (add aria-hidden="true" to decorative icons)`);
  const f = await page.evaluate(fit);
  if (f.overflow > 0) fail(`${w}px: the page scrolls sideways by ${f.overflow}px`);
  if (f.cut.length) fail(`${w}px: mobile bar button(s) off screen or cut off: ${f.cut.join(', ')}`);
  console.log(`${w}px: landmarks, article headings, SVG names, fit checked; ${await heroContrast(page, w)}`);
  await page.context().close();
}

await browser.close();
server.close();
console.log(failed ? `${failed} failure(s)` : 'OK: focus stays visible, rings meet 3:1, structure, fit and hero contrast pass');
process.exit(failed ? 1 : 0);
