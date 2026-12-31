import puppeteer from 'puppeteer-core';
import fs from 'fs';

const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
const auth = JSON.parse(fs.readFileSync('/tmp/lens-auth.json', 'utf8'));

const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile-dbg',
  args: [`--load-extension=${EXT}`, `--disable-extensions-except=${EXT}`, '--no-first-run', '--no-default-browser-check', '--window-size=1280,820'],
  defaultViewport: { width: 1280, height: 800 },
});
await new Promise(r => setTimeout(r, 5000));

// seed via any onboarding page like capture4 does
const pages = await browser.pages();
let ob = pages.find(p => p.url().includes('onboarding.html'));
if (ob) {
  const authPayload = { accessToken: auth.accessToken, refreshToken: auth.refreshToken,
    expiresAt: Date.now() + (auth.expiresIn || 3600) * 1000, user: auth.user };
  const seeded = await ob.evaluate(async (a) => {
    await chrome.storage.local.set({ auth: a });
    return !!(await chrome.storage.local.get('auth')).auth?.accessToken;
  }, authPayload);
  console.log('1. seed result:', seeded);
} else {
  console.log('1. NO ONBOARDING PAGE FOUND — seed impossible');
}

// inspect what the SERVICE WORKER sees
const targets = await browser.targets();
const sw = targets.find(t => t.type() === 'service_worker' && t.url().startsWith('chrome-extension://'));
if (!sw) { console.log('2. NO SERVICE WORKER'); process.exit(1); }
const swWorker = await sw.worker();
const swView = await swWorker.evaluate(async () => {
  const { auth } = await chrome.storage.local.get('auth');
  return {
    hasAuth: !!auth,
    expiresAt: auth?.expiresAt,
    nowMs: Date.now(),
    futureMarginSec: auth ? Math.round((auth.expiresAt - Date.now())/1000) : null,
    hasUser: !!auth?.user,
    email: auth?.user?.email,
    tokenPrefix: auth?.accessToken?.slice(0, 20),
  };
});
console.log('2. SW storage view:', JSON.stringify(swView));
await browser.close();
process.exit(0);
