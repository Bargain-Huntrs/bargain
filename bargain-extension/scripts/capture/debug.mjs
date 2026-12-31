import puppeteer from 'puppeteer-core';
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile2',
  args: ['--load-extension=/Volumes/Os_Sites/Bargain/bargain-extension/dist', '--no-first-run'],
  defaultViewport: { width: 1280, height: 800 },
});
await new Promise(r => setTimeout(r, 4000));
for (const t of await browser.targets()) {
  console.log(t.type(), '|', t.url().slice(0, 90));
}
// also check background/service worker state at chrome://extensions
const p = await browser.newPage();
await p.goto('chrome://extensions', { waitUntil: 'domcontentloaded' });
await new Promise(r => setTimeout(r, 2000));
console.log('--- extensions page snapshot ---');
const txt = await p.evaluate(() => document.body.innerText.slice(0, 400));
console.log(txt);
await browser.close();
