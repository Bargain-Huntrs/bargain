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
// wait for extension onboarding to auto-open, then use it
await new Promise(r => setTimeout(r, 6000));
const pages = await browser.pages();
let ob = pages.find(p => p.url().includes('onboarding.html'));
if (!ob) {
  ob = await browser.newPage();
  await ob.goto(`chrome-extension://${extId}/onboarding/onboarding.html`, { waitUntil: 'domcontentloaded' });
}
await new Promise(r => setTimeout(r, 1500));
const authPayload = {
  accessToken: auth.accessToken,
  refreshToken: auth.refreshToken,
  expiresAt: Date.now() + (auth.expiresIn || 3600) * 1000,
  user: auth.user,
};
const seeded = await ob.evaluate(async (a) => {
  await chrome.storage.local.set({ auth: a });
  const { auth: back } = await chrome.storage.local.get('auth');
  return !!back?.accessToken;
}, authPayload);
console.log('auth seeded:', seeded);

const page = await browser.newPage();
await page.goto('https://www.bestbuy.com/product/apple-airpods-4-wireless-earbuds-bluetooth-headphones-personalized-spatial-audio-sweat-and-water-resistant-usb-c-charging-case-white/J75GZYF24V', { waitUntil: 'domcontentloaded', timeout: 45000 }).catch(e => console.log('nav warn:', e.message.slice(0, 80)));
console.log('product page loading — waiting for Lens overlay');
await new Promise(r => setTimeout(r, 15000));
await page.screenshot({ path: '/tmp/lens-shot/shot-bestbuy-1.png' });
const overlay = await page.evaluate(() => {
  const el = document.querySelector('[id*="bargain"], [class*="bargain"], [data-bh-lens], #bh-lens-root');
  return el ? el.outerHTML.slice(0, 300) : 'NO OVERLAY FOUND';
});
console.log('overlay check:', overlay.slice(0, 200));
console.log('shot saved');
await browser.close();
process.exit(0);
