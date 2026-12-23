// Captures the real product screens that build.py animates.
// DataBreaker and Listed come from their live sites; Listed uses the public demo on its landing page, so nothing is saved.
// Veil runs from a clone of its repo: two browsers talk over a real P2P channel through the repo's local test broker.
//   VEIL_DIR=<veil clone> PHOTO=<jpeg with EXIF> OUT=<folder> node capture.cjs [databreaker|listed|veil]
const { chromium } = require('playwright-core');
const path = require('path');
const { VEIL_DIR, PHOTO, OUT } = process.env;
const SIZES = { wide: { width: 1000, height: 620 }, narrow: { width: 390, height: 440 } };
const LOCALES = { en: 'en-US' };

async function open(browser, size, locale, url, extra = {}) {
  const ctx = await browser.newContext({ viewport: SIZES[size], deviceScaleFactor: 2, colorScheme: 'dark', locale: LOCALES[locale], reducedMotion: 'reduce', ...extra });
  const page = await ctx.newPage();
  page.setDefaultTimeout(20000);
  await page.goto(url);
  return page;
}
const snap = (page, name) => page.screenshot({ path: path.join(OUT, `${name}.png`) });
const top = async (loc, pad) => { await loc.evaluate((e, pad) => scrollTo({ top: e.getBoundingClientRect().top + scrollY - pad, behavior: 'instant' }), pad); await loc.page().waitForTimeout(300); };

async function databreaker(b, size, loc) {
  const p = await open(b, size, loc, 'https://databreaker-ashy.vercel.app/');
  const wantsPt = loc === 'pt', isPt = async () => /Escolher|arquivos/i.test(await p.textContent('#browseBtn'));
  if (await isPt() !== wantsPt) await p.click('#langBtn');
  await p.setInputFiles('input[type=file]', PHOTO);
  await p.waitForSelector('#criticalBanner:not(.hidden)');
  await p.click('[data-filter=critical]');
  await top(p.locator(size === 'wide' ? '#workspace' : '#criticalBanner'), size === 'wide' ? 16 : 24);
  await snap(p, `databreaker-${size}-${loc}-a`);
  await p.click('#cleanBtn');
  await p.waitForSelector('#diffPanel:not(.hidden)');
  await p.waitForFunction(() => document.querySelector('#diffStats').children.length > 3);
  await p.evaluate(() => { document.body.style.paddingBottom = '600px'; }); // room to scroll the last panel to the top
  await top(p.locator('#diffPanel'), 24);
  await snap(p, `databreaker-${size}-${loc}-b`);
}

async function listed(b, size, loc) {
  const wide = size === 'wide'; // the list sits beside the headline from 1280px up, so frame just the list there
  const p = await open(b, size, loc, 'https://listedme.vercel.app/', wide ? { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 3 } : {});
  const vote = (g) => p.locator('button', { hasText: g }).first();
  await vote('Terraria').waitFor();
  await p.waitForLoadState('networkidle');
  await p.addStyleTag({ content: 'header{visibility:hidden!important}' }); // the sticky bar would cover the list
  const panel = p.locator('xpath=(//*[.//button[contains(.,"Terraria")] and .//button[contains(.,"7KQ9XM")]])[last()]');
  const shot = async (n) => {
    if (!wide) { await top(panel, 12); return snap(p, `listed-${size}-${loc}-${n}`); }
    const r = await panel.boundingBox(), width = Math.max(r.width + 40, (r.height + 40) * 1000 / 620), height = width * .62;
    await p.screenshot({ path: path.join(OUT, `listed-${size}-${loc}-${n}.png`), clip: { x: Math.min(r.x + r.width / 2 - width / 2, 1280 - width), y: r.y + r.height / 2 - height / 2, width, height } });
  };
  await shot('a');
  await vote('Terraria').click(); await p.mouse.move(2, 2);
  await p.waitForTimeout(700);
  await shot('b');
}

async function veil(b) {
  const broker = require(path.join(VEIL_DIR, 'tests/e2e/broker.cjs')), url = `file://${VEIL_DIR}/index.html#conversa`;
  await broker.start(8899);
  const host = await open(b, 'wide', 'en', url), guest = await open(b, 'narrow', 'en', url, { viewport: { width: 390, height: 640 }, hasTouch: true, isMobile: true });
  for (const p of [host, guest]) {
    await p.waitForTimeout(800);
    await p.click('.disclosure-head[aria-controls="p2p-net-body"]');
    await p.selectOption('#p2p-broker-url', 'custom');
    await p.fill('#p2p-broker-custom-url', 'wss://localhost:8899/mqtt');
    await p.locator('#p2p-broker-custom-url').blur();
    await p.click('.disclosure-head[aria-controls="p2p-net-body"]');
  }
  await host.click('#p2p-generate');
  await host.waitForFunction(() => document.querySelector('#p2p-auto-status').textContent.includes('Room available'));
  await host.evaluate(() => scrollTo(0, 0)); await host.waitForTimeout(700);
  await snap(host, 'veil-wide-en-a');
  const invite = await host.textContent('#p2p-code');
  await guest.click('#p2p-guest');
  await guest.evaluate(() => scrollTo(0, 0)); await guest.waitForTimeout(500);
  await snap(guest, 'veil-narrow-en-a');
  await guest.fill('#p2p-join-code', invite);
  await guest.click('#p2p-join');
  for (const p of [host, guest]) await p.waitForFunction(() => window.VEIL_P2P_DIAGNOSTICS.status().connected);
  const say = async (from, to, text) => {
    await from.fill('#p2p-draft', text); await from.click('#p2p-send');
    await to.waitForFunction((t) => document.getElementById('p2p-messages').textContent.includes(t), text);
  };
  await say(host, guest, 'Did you get in?');
  await say(guest, host, "I'm in. The verification code matches here.");
  await say(host, guest, 'Same here. Sending you the file now.');
  await host.waitForTimeout(800);
  for (const p of [host, guest]) await p.evaluate(() => { document.activeElement.blur(); scrollTo(0, 0); });
  await snap(host, 'veil-wide-en-b'); await snap(guest, 'veil-narrow-en-b');
}

(async () => {
  const which = process.argv[2], b = await chromium.launch({ channel: 'chrome', args: ['--ignore-certificate-errors', '--disable-features=WebRtcHideLocalIpsWithMdns'] });
  const jobs = which === 'veil' ? [veil(b)] : Object.keys(LOCALES).flatMap((l) => Object.keys(SIZES).map((s) => ({ databreaker, listed })[which](b, s, l)));
  const bad = (await Promise.allSettled(jobs)).filter((r) => r.reason);
  bad.forEach((r) => console.error(which, r.reason.message.slice(0, 300)));
  await b.close(); console.log(which, bad.length ? 'FAILED' : 'ok'); process.exit(bad.length ? 1 : 0);
})();
