import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import CurtainMusic from "./CurtainMusic.vue";

// A message as the window gets it: from an origin, and from a window (`source`), the embed's own when `from` is given.
const say = async (origin: string, from?: unknown) => {
  const event = new MessageEvent("message", { origin, data: { type: "ready" } });
  Object.defineProperty(event, "source", { value: from ?? null });
  window.dispatchEvent(event);
  await nextTick();
};
/** The embed's window: the iframe's `contentWindow`, which happy-dom does not load, stood in for. */
const embed = (frame: Element) => { const w = {}; Object.defineProperty(frame, "contentWindow", { value: w }); return w; };

test("at mount: the listening line, and no sign of the player being ready", async () => {
  const { find } = await mount(CurtainMusic);
  const music = find("[data-test=curtain-music]")!;
  assert.ok(music.classList.contains("curtain__cartouche"));
  assert.ok(music.querySelector("a[data-test=curtain-listen]"));
  assert.equal(music.hasAttribute("data-ready"), false);
});

test("the player: Spotify's embed, themed, 80 px, encrypted media only, with no referrer and a title", async () => {
  const { find } = await mount(CurtainMusic);
  await nextTick();
  const frame = find("iframe")!;
  assert.equal(frame.getAttribute("src"), "https://open.spotify.com/embed/track/06FOI8vMw8ch8oNmWssBsi?theme=0");
  assert.equal(frame.getAttribute("width"), "100%");
  assert.equal(frame.getAttribute("height"), "80");
  assert.equal(frame.getAttribute("allow"), "encrypted-media");
  assert.equal(frame.getAttribute("referrerpolicy"), "no-referrer");
  assert.equal(frame.getAttribute("title"), "Clair de lune — Debussy, sur Spotify");
  for (const a of ["autoplay", "autofocus", "tabindex", "sandbox"]) assert.equal(frame.hasAttribute(a), false, a);
});

test("a message from the embed makes the player ready; one from another origin, or from another window, does not", async () => {
  const { find } = await mount(CurtainMusic);
  await nextTick();
  const w = embed(find("iframe")!);
  await say("https://evil.example", w);
  assert.equal(find("[data-test=curtain-music]")!.hasAttribute("data-ready"), false);
  await say("https://open.spotify.com");
  await say("https://open.spotify.com", {});
  assert.equal(find("[data-test=curtain-music]")!.hasAttribute("data-ready"), false);
  await say("https://open.spotify.com", w);
  assert.equal(find("[data-test=curtain-music]")!.getAttribute("data-ready"), "");
});

test("once unmounted, a message has no effect", async () => {
  const { find, unmount } = await mount(CurtainMusic);
  await nextTick();
  const music = find("[data-test=curtain-music]")!;
  const w = embed(find("iframe")!);
  unmount();
  await say("https://open.spotify.com", w);
  assert.equal(music.hasAttribute("data-ready"), false);
});
