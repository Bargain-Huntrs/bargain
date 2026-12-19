import { build, context } from "esbuild";
import { cpSync, mkdirSync, rmSync, existsSync } from "fs";

const watch = process.argv.includes("--watch");

const shared = {
  bundle: true,
  format: "iife",
  target: "chrome110",
  sourcemap: watch ? "inline" : false,
  minify: !watch,
  outdir: "dist",
  logLevel: "info",
};

rmSync("dist", { recursive: true, force: true });
mkdirSync("dist", { recursive: true });

// static assets
cpSync("public", "dist", { recursive: true });

const entries = {
  entryPoints: [
    "src/background/sw.ts",
    "src/content/index.ts",
    "src/popup/popup.ts",
    "src/onboarding/onboarding.ts",
  ],
  ...shared,
};

if (watch) {
  const ctx = await context(entries);
  await ctx.watch();
  console.log("watching…");
} else {
  await build(entries);
  console.log("built → dist/");
}
