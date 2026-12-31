import puppeteer from 'puppeteer-core';
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: '/tmp/lens-shot/profile3',
  args: ['--load-extension=/Volumes/Os_Sites/Bargain/bargain-extension/dist', '--no-first-run'],
});
await new Promise(r => setTimeout(r, 3000));
const p = await browser.newPage();
await p.goto('chrome://extensions', { waitUntil: 'domcontentloaded' });
await new Promise(r => setTimeout(r, 2000));
const info = await p.evaluate(() => {
  const mgr = document.querySelector('extensions-manager');
  const out = [];
  function deep(root) {
    if (!root) return;
    const items = root.querySelectorAll ? root.querySelectorAll('extensions-item') : [];
    for (const it of items) {
      const sr = it.shadowRoot;
      const name = sr?.querySelector('#name')?.textContent?.trim();
      const id = it.id;
      out.push({ name, id });
    }
  }
  const itemList = mgr?.shadowRoot?.querySelector('extensions-item-list');
  deep(itemList?.shadowRoot);
  return out;
});
console.log(JSON.stringify(info));
// also check load errors
const errs = await p.evaluate(() => {
  const mgr = document.querySelector('extensions-manager');
  const items = mgr?.shadowRoot?.querySelector('extensions-item-list')?.shadowRoot?.querySelectorAll('extensions-item') || [];
  const out = [];
  for (const it of items) {
    const errs = it.shadowRoot?.querySelector('#errors-button')?.textContent?.trim();
    if (errs) out.push({ id: it.id, errs });
  }
  return out;
});
console.log('errors:', JSON.stringify(errs));
await browser.close();
