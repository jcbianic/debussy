import { mkdtempSync, renameSync, rmSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

/**
 * A real WebM of `seconds`, written to `path`: Playwright films a page of one colour `[r, g, b]` where a clock counts in large digits, so two clips
 * tell themselves apart and their playback can be followed. No ffmpeg, no binary in the repository (it is VP8, which the browsers read).
 * `browser` is a launched Playwright browser; the context it opens is its own and is closed here, which is what finishes the file.
 */
export async function filmed(browser, path, { seconds = 2, rgb = [60, 120, 200] } = {}) {
  const dir = mkdtempSync(join(tmpdir(), "debussy-webm-"));
  const size = { width: 320, height: 200 };
  const context = await browser.newContext({ viewport: size, recordVideo: { dir, size } });
  try {
    const page = await context.newPage();
    await page.setContent(`<body style="margin:0;display:grid;place-items:center;height:100vh;background:rgb(${rgb});color:#fff;font:700 96px monospace"><span id=t>0</span>`);
    await page.evaluate(() => { const t0 = performance.now(); setInterval(() => { document.getElementById("t").textContent = ((performance.now() - t0) / 1000).toFixed(1); }, 50); });
    await page.waitForTimeout(seconds * 1000);
  } finally {
    await context.close();   // the video is finished when its page is closed
  }
  const [raw] = readdirSync(dir);
  renameSync(join(dir, raw), path);
  rmSync(dir, { recursive: true, force: true });
  return path;
}
