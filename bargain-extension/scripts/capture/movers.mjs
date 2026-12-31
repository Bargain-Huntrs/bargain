import puppeteer from 'puppeteer-core';
import fs from 'fs';

const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: true,
  args: ['--no-first-run', '--window-size=1280,2000'],
  defaultViewport: { width: 1280, height: 2000 },
});
const page = await browser.newPage();
await page.setUserAgent('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36');
await page.goto('https://www.amazon.com/gp/movers-and-shakers', { waitUntil: 'domcontentloaded', timeout: 45000 });
await new Promise(r => setTimeout(r, 5000));
const items = await page.evaluate(() => {
  const out = [];
  // grid cards
  document.querySelectorAll('[id^="p13n-asin"], .zg-grid-general-faceout, .p13n-sc-truncate, a.a-link-normal[href*="/dp/"]').forEach(el => {
    const t = (el.textContent || '').trim().replace(/\s+/g, ' ');
    if (t.length > 25 && t.length < 200) out.push(t);
  });
  return [...new Set(out)].slice(0, 40);
});
console.log('items found:', items.length);
items.slice(0, 10).forEach(t => console.log(' -', t.slice(0, 90)));
fs.writeFileSync('/tmp/movers-raw.json', JSON.stringify(items, null, 1));
const title = await page.title();
console.log('page title:', title.slice(0, 60));
await browser.close();
process.exit(0);
