import { test } from "node:test";
import assert from "node:assert/strict";
import { paintedFirst } from "../utils/painted.ts";

const LOADED = '<link rel="modulepreload" as="script" crossorigin href="/_nuxt/entry.js">', SCRIPT = '<script type="module" src="/_nuxt/entry.js" crossorigin></script>';

test("a page's script starts after its first frame, or after half a second without one; it is fetched as before, and nothing else of the head changes", () => {
  const [tags, title] = paintedFirst([`<meta charset="utf-8">${LOADED}${SCRIPT}<script>"theme"</script>`, "<title>Accueil</title>"]) as [string, string];
  const [starts, code] = /<script type="module">(.*?)<\/script>/.exec(tags) as unknown as [string, string];
  assert.deepEqual([tags.replace(starts, ""), title], [`<meta charset="utf-8">${LOADED}<script>"theme"</script>`, "<title>Accueil</title>"]);
  const asked: string[] = [], frames: (() => void)[] = [], timers = new Map<number, () => void>();
  new Function("requestAnimationFrame", "setTimeout", "load", code.replace("import(", "load("))(
    (f: () => void) => frames.push(f), (f: () => void, ms = 0) => timers.set(ms, f), (src: string) => asked.push(src));
  frames[0]!();
  assert.deepEqual([asked, [...timers.keys()].sort()], [[], [0, 500]], "a frame is painted after what is asked of it has run");
  timers.get(0)!();
  assert.deepEqual(asked, ["/_nuxt/entry.js"]);
  timers.get(500)!();
  assert.deepEqual(new Set(asked), new Set(["/_nuxt/entry.js"]), "the same module, which the browser runs once");
});
