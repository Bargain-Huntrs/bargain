import puppeteer from 'puppeteer-core';
const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile4',
  dumpio: true,
  args: [`--load-extension=${EXT}`, `--disable-extensions-except=${EXT}`, '--no-first-run'],
});
await new Promise(r => setTimeout(r, 4000));
const p = await browser.newPage();
await p.goto('chrome://extensions', { waitUntil: 'domcontentloaded' });
await new Promise(r => setTimeout(r, 2000));
const info = await p.evaluate(() => {
  const items = document.querySelector('extensions-manager')?.shadowRoot
    ?.querySelector('extensions-item-list')?.shadowRoot
    ?.querySelectorAll('extensions-item') || [];
  const out = [];
  for (const it of items) out.push({ id: it.id, name: it.shadowRoot?.querySelector('#name')?.textContent?.trim() });
  return out;
});
console.log('EXTS:', JSON.stringify(info));
await browser.close();
