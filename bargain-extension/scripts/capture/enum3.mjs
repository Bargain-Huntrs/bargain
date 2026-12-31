import puppeteer from 'puppeteer-core';
import fs from 'fs';
const EXT = '/Volumes/Os_Sites/Bargain/bargain-extension/dist';
const PROF = '/tmp/lens-shot/profile5';
const browser = await puppeteer.launch({
  executablePath: '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
  headless: false,
  userDataDir: PROF,
  args: [`--load-extension=${EXT}`, `--disable-extensions-except=${EXT}`, '--no-first-run', '--no-default-browser-check'],
});
await new Promise(r => setTimeout(r, 5000));
// ground truth: profile Preferences holds extension ids
try {
  const pref = JSON.parse(fs.readFileSync(`${PROF}/Default/Preferences`, 'utf8'));
  const exts = pref?.extensions?.settings || {};
  for (const [id, v] of Object.entries(exts)) {
    console.log('EXT:', id, '|', (v.manifest?.name || '').slice(0, 50), '| state:', v.state, '| path:', (v.path||'').slice(-40));
  }
  if (!Object.keys(exts).length) console.log('NO extensions in Preferences');
} catch (e) { console.log('pref read err:', e.message); }
for (const t of await browser.targets()) console.log('target:', t.type(), t.url().slice(0, 70));
await browser.close();
process.exit(0);
