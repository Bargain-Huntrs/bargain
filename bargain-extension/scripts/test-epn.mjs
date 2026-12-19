// Runtime test for the single EPN rover utility: bundle the TS module with
// esbuild, import it, and verify exact passive tracking reconstruction.
import { build } from "esbuild";
import { mkdtempSync, readFileSync, rmSync } from "fs";
import { join } from "path";
import { tmpdir } from "os";
import assert from "node:assert/strict";

const dir = mkdtempSync(join(tmpdir(), "lens-epn-test-"));
const outfile = join(dir, "epn.mjs");
await build({ entryPoints: ["src/shared/epn.ts"], bundle: true, format: "esm", outfile, logLevel: "silent" });
const { epnRoverUrl } = await import(`file://${outfile}`);
const out = epnRoverUrl("https://www.ebay.com/itm/123456789012?hash=item1abc&_trksid=p2342");
assert.equal(
  out,
  "https://www.ebay.com/itm/123456789012?mkcid=1&mkrid=711-53200-19255-0&siteid=0&campid=5339286971&toolid=20014&mkevt=1",
);
assert.equal(epnRoverUrl("https://example.com/itm/123"), "https://example.com/itm/123");
assert.equal(epnRoverUrl(null), "#");
rmSync(dir, { recursive: true, force: true });
console.log("epn rover utility: exact template verified");
