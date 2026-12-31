import puppeteer from 'puppeteer-core';
import fs from 'fs';
import crypto from 'crypto';

const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
const hex = crypto.createHash('sha256').update(EXT).digest('hex').slice(0, 32);
const extId = [...hex].map(c => String.fromCharCode(97 + parseInt(c, 16))).join('');
const auth = JSON.parse(fs.readFileSync('/tmp/lens-auth.json', 'utf8'));

const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile6',
  args: [`--load-extension=${EXT}`, `--disable-extensions-except=${EXT}`, '--no-first-run', '--no-default-browser-check', '--window-size=1280,820'],
  defaultViewport: { width: 1280, height: 800 },
});
await new Promise(r => setTimeout(r, 5000));
const pages = await browser.pages();
let ob = pages.find(p => p.url().includes('onboarding.html'));
if (ob) {
  const authPayload = { accessToken: auth.accessToken, refreshToken: auth.refreshToken,
    expiresAt: Date.now() + (auth.expiresIn || 3600) * 1000, user: auth.user };
  const seeded = await ob.evaluate(async (a) => {
    await chrome.storage.local.set({ auth: a });
    return !!(await chrome.storage.local.get('auth')).auth?.accessToken;
  }, authPayload);
  console.log('auth re-seeded:', seeded);
}

const page = await browser.newPage();
// search-driven: always lands on a live product
await page.goto('https://www.bestbuy.com/site/searchpage.jsp?st=airpods+pro', { waitUntil: 'domcontentloaded', timeout: 45000 });
await new Promise(r => setTimeout(r, 4000));
const href = await page.evaluate(() => {
  const a = document.querySelector('.sku-title a, h2.sku-title a, a[href*="/site/"][href*=".p"]');
  return a ? a.href : null;
});
console.log('product link:', (href || 'NONE').slice(0, 100));
if (!href) { await page.screenshot({ path: '/tmp/lens-shot/debug-search.png' }); await browser.close(); process.exit(1); }
await page.goto(href, { waitUntil: 'domcontentloaded', timeout: 45000 });
await new Promise(r => setTimeout(r, 15000));
await page.screenshot({ path: '/tmp/lens-shot/shot-bestbuy-comps.png' });
const overlay = await page.evaluate(() => {
  const el = document.getElementById('bargain-lens-host');
  return el ? 'OVERLAY PRESENT' : 'NO OVERLAY';
});
console.log('overlay:', overlay);
const title = await page.title();
console.log('page title:', title.slice(0, 80));
await browser.close();
process.exit(0);
