import puppeteer from 'puppeteer-core';
import fs from 'fs';
import crypto from 'crypto';

const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
// unpacked-extension ID derivation: sha256 of path, first 32 hex chars, 0-f -> a-p
const hex = crypto.createHash('sha256').update(EXT).digest('hex').slice(0, 32);
const extId = [...hex].map(c => String.fromCharCode(97 + parseInt(c, 16))).join('');
console.log('computed extension id:', extId);

const auth = JSON.parse(fs.readFileSync('/tmp/lens-auth.json', 'utf8'));
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile3',
  args: [`--load-extension=${EXT}`, '--no-first-run'],
  defaultViewport: { width: 1280, height: 800 },
});

const page = await browser.newPage();
const resp = await page.goto(`chrome-extension://${extId}/onboarding/onboarding.html`, { waitUntil: 'domcontentloaded', timeout: 15000 }).catch(e => null);
const title = await page.title().catch(() => '');
console.log('onboarding page title:', title || '(failed to load)');
if (!title) {
  console.log('trying to enumerate via targets after waking SW…');
  for (const t of await browser.targets()) console.log(t.type(), t.url().slice(0, 80));
  await browser.close();
  process.exit(1);
}

const authPayload = {
  accessToken: auth.accessToken,
  refreshToken: auth.refreshToken,
  expiresAt: Date.now() + (auth.expiresIn || 3600) * 1000,
  user: auth.user,
};
const seeded = await page.evaluate(async (a) => {
  await chrome.storage.local.set({ auth: a });
  const { auth: back } = await chrome.storage.local.get('auth');
  return !!back;
}, authPayload);
console.log('auth seeded:', seeded);

await page.goto('https://www.bestbuy.com/product/apple-airpods-4-wireless-earbuds-bluetooth-headphones-personalized-spatial-audio-sweat-and-water-resistant-usb-c-charging-case-white/J75GZYF24V', { waitUntil: 'domcontentloaded', timeout: 45000 });
console.log('product page loaded — waiting for Lens overlay');
await new Promise(r => setTimeout(r, 14000));
await page.screenshot({ path: '/tmp/lens-shot/shot-bestbuy-1.png' });
console.log('shot saved');
await browser.close();
