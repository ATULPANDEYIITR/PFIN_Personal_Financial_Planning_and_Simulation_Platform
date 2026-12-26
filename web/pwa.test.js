import test from "node:test";
import assert from "node:assert/strict";
import { access, readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const webRoot = path.dirname(fileURLToPath(import.meta.url));

test("web app manifest is valid and points to a local icon", async () => {
  const manifest = JSON.parse(await readFile(path.join(webRoot, "manifest.webmanifest"), "utf8"));
  assert.equal(manifest.name, "PFIN | Personal Financial Planning");
  assert.equal(manifest.start_url, "./");
  assert.equal(manifest.scope, "./");
  assert.equal(manifest.display, "standalone");
  assert.ok(manifest.icons.some((icon) => icon.src === "./icons/pfin-icon.svg"));
  await access(path.join(webRoot, "icons/pfin-icon.svg"));
});

test("offline shell precaches every runtime dependency used by the app", async () => {
  const serviceWorker = await readFile(path.join(webRoot, "service-worker.js"), "utf8");
  const requiredAssets = [
    "index.html",
    "styles.css",
    "app.js",
    "auth.js",
    "cases.js",
    "simulation.js",
    "planning.js",
    "worker-runtime.js",
    "simulation.worker.js",
    "manifest.webmanifest",
    "icons/pfin-icon.svg",
  ];

  for (const asset of requiredAssets) {
    assert.ok(serviceWorker.includes(`"./${asset}"`), `Missing precache entry for ${asset}`);
    await access(path.join(webRoot, asset));
  }
});

test("entry page uses local assets and declares worker and manifest permissions", async () => {
  const html = await readFile(path.join(webRoot, "index.html"), "utf8");
  assert.match(html, /rel="manifest" href="manifest\.webmanifest"/);
  assert.match(html, /worker-src 'self'/);
  assert.match(html, /connect-src 'self'/);
  assert.match(html, /id="install-app"/);
  assert.match(html, /id="auth-gate"/);
  assert.match(html, /id="case-workspace"/);
  assert.doesNotMatch(html, /<script[^>]+src="https?:\/\//i);
  assert.doesNotMatch(html, /<link[^>]+href="https?:\/\//i);
});
