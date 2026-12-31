import puppeteer from 'puppeteer-core';
import fs from 'fs';

const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
const PROFILE = '/tmp/lens-shot/profile';
const auth = JSON.parse(fs.readFileSync('/tmp/lens-auth.json', 'utf8'));

const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: PROFILE,
  args: [
    `--load-extension=${EXT}`,
    '--no-first-run',
    '--window-size=1280,800',
  ],
  defaultViewport: { width: 1280, height: 800 },
});

// find the extension service worker target → extension id
await new Promise(r => setTimeout(r, 2500));
const targets = await browser.targets();
const sw = targets.find(t => t.type() === 'service_worker' && t.url().startsWith('chrome-extension://'));
if (!sw) { console.error('no extension service worker found'); process.exit(1); }
const extId = new URL(sw.url()).host;
console.log('extension id:', extId);

// seed auth into extension storage via the onboarding page
const page = await browser.newPage();
await page.goto(`chrome-extension://${extId}/onboarding/onboarding.html`, { waitUntil: 'domcontentloaded' });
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

// navigate to a Best Buy product page — Apple AirPods (high-volume, comps near-certain)
await page.goto('https://www.bestbuy.com/product/apple-airpods-4-wireless-earbuds-bluetooth-headphones-personalized-spatial-audio-sweat-and-water-resistant-usb-c-charging-case-white/J75GZYF24V', { waitUntil: 'domcontentloaded', timeout: 45000 });
console.log('product page loaded, waiting for Lens overlay…');
await new Promise(r => setTimeout(r, 12000));
await page.screenshot({ path: '/tmp/lens-shot/shot-bestbuy-1.png' });
console.log('shot 1 saved');
await browser.close();
