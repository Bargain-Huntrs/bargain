import puppeteer from 'puppeteer-core';
import fs from 'fs';
const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
const auth = JSON.parse(fs.readFileSync('/tmp/lens-auth.json', 'utf8'));
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile-check',
  args: [`--load-extension=${EXT}`, `--disable-extensions-except=${EXT}`, '--no-first-run', '--no-default-browser-check', '--window-size=1280,820'],
  defaultViewport: { width: 1280, height: 800 },
});
await new Promise(r => setTimeout(r, 5000));
const pages = await browser.pages();
let ob = pages.find(p => p.url().includes('onboarding.html'));
if (ob) {
  const authPayload = { accessToken: auth.accessToken, refreshToken: auth.refreshToken,
    expiresAt: Date.now() + (auth.expiresIn || 3600) * 1000, user: auth.user };
  await ob.evaluate(async (a) => {
    await chrome.storage.local.set({ auth: a });
  }, authPayload);
  console.log('seeded');
}
const page = await browser.newPage();
await page.goto('https://www.bestbuy.com/site/searchpage.jsp?st=airpods+pro', { waitUntil: 'domcontentloaded', timeout: 45000 });
await new Promise(r => setTimeout(r, 4000));
const href = await page.evaluate(() => {
  const a = document.querySelector('.sku-title a, h2.sku-title a, a[href*="/site/"][href*=".p"]');
  return a ? a.href : null;
});
await page.goto(href, { waitUntil: 'domcontentloaded', timeout: 45000 });
await new Promise(r => setTimeout(r, 15000));
// inspect the overlay content — which state rendered?
const state = await page.evaluate(() => {
  const host = document.getElementById('bargain-lens-host');
  if (!host) return 'NO HOST';
  const root = host.shadowRoot;
  if (!root) return 'NO SHADOW ROOT';
  const text = root.textContent || '';
  if (text.includes('Connect your BargainHuntrs')) return 'SIGNED-OUT STATE';
  if (text.includes('quota') || text.includes('Quota') || text.includes('limit')) return 'QUOTA STATE: ' + text.slice(0, 150);
  return 'OTHER: ' + text.slice(0, 200);
});
console.log('overlay state:', state);
await page.screenshot({ path: '/tmp/lens-shot/shot-state-check.png' });
await browser.close();
process.exit(0);
