import puppeteer from 'puppeteer-core';
import fs from 'fs';
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: true,
  args: ['--no-first-run'],
  defaultViewport: { width: 1280, height: 2400 },
});
const page = await browser.newPage();
await page.setUserAgent('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36');
await page.goto('https://www.amazon.com/gp/movers-and-shakers', { waitUntil: 'networkidle2', timeout: 60000 });
await new Promise(r => setTimeout(r, 4000));
// scroll to trigger lazy loading
await page.evaluate(() => window.scrollBy(0, 1500));
await new Promise(r => setTimeout(r, 2500));
// grab all anchor texts pointing at product pages
const items = await page.evaluate(() => {
  const out = new Set();
  document.querySelectorAll('a[href*="/dp/"], a[href*="/gp/product/"]').forEach(a => {
    const t = (a.textContent || '').trim().replace(/\s+/g, ' ');
    if (t.length > 30 && t.length < 250) out.add(t);
  });
  return [...out];
});
console.log('dp-link items:', items.length);
items.slice(0, 8).forEach(t => console.log(' -', t.slice(0, 95)));
if (!items.length) {
  const html = await page.content();
  fs.writeFileSync('/tmp/movers-page.html', html);
  console.log('html dumped, len:', html.length);
  // look for common markers
  console.log('has zg-grid:', html.includes('zg-grid'), '| has faceout:', html.includes('faceout'), '| captcha:', html.includes('captcha') || html.includes('Captcha'));
}
fs.writeFileSync('/tmp/movers-raw.json', JSON.stringify(items, null, 1));
await browser.close();
process.exit(0);
