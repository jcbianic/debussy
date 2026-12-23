import { test } from "node:test";
import assert from "node:assert/strict";
import { h, nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import Curtain from "./Curtain.vue";
import { ROOM } from "../../utils/curtain.ts";

test("down: the drawing, the word and the status; no button, nothing to do but wait", async () => {
  const { find } = await mount(Curtain, { state: "down" });
  assert.ok(find("[data-test=curtain] .curtain__world[aria-hidden=true]"));
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Debussy redémarre…");
  assert.equal(find("button"), null);
  assert.equal(find("[data-test=curtain-failed]"), null);
  assert.equal(find(".curtain-host")!.getAttribute("data-state"), "down");
});

test("failed: it says so, and offers to try again", async () => {
  const { find, emitted } = await mount(Curtain, { state: "failed" });
  assert.equal(find(".curtain-host")!.getAttribute("data-state"), "failed");
  assert.match(find("[data-test=curtain-failed]")!.textContent!, /Debussy ne répond pas\./);
  (find("[data-test=curtain-retry]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retry, [[]]);
});

test("failed: the cartouche is drawn by Vue, with the word, the alert and the button", async () => {
  const { find } = await mount(Curtain, { state: "failed" });
  const failed = find("[data-test=curtain-failed]")!;
  assert.ok(failed.classList.contains("curtain__cartouche"));
  assert.ok(failed.querySelector('use[href="#curtain-word"]'));
  assert.ok(failed.querySelector("[role=alert]"));
  assert.ok(failed.querySelector("[data-test=curtain-retry].curtain__retry"));
});

test("failed: the button has the focus, on mount and when the wait turns into a failure", async () => {
  const first = await mount(Curtain, { state: "failed" });
  assert.ok(document.activeElement === first.find("[data-test=curtain-retry]"), "focus on Réessayer at mount");
  first.unmount();
  const later = await mount(Curtain, { state: "down" });
  assert.notEqual(document.activeElement?.getAttribute("data-test"), "curtain-retry");
  await later.set({ state: "failed" });
  assert.ok(document.activeElement === later.find("[data-test=curtain-retry]"), "focus on Réessayer after the failure");
  later.unmount();
});

test("up: the scene runs and the slot is drawn in the door's cartouche, with no failure and no button of its own", async () => {
  const { find } = await mount(Curtain, { state: "up" }, { default: () => h("input", { "data-test": "in" }) });
  assert.equal(find(".curtain-host")!.getAttribute("data-state"), "up");
  assert.ok(find("[data-test=curtain] .curtain__world"));
  assert.ok(find(".curtain__cartouche.curtain-door [data-test=in]"));
  assert.equal(find(".curtain-failed"), null);
  assert.equal(find("[data-test=curtain-failed]"), null);
  assert.equal(find("button"), null);
});

test("down and failed: no door cartouche", async () => {
  for (const state of ["down", "failed"] as const) {
    const { find, unmount } = await mount(Curtain, { state });
    assert.equal(find(".curtain-door"), null);
    unmount();
  }
});

test("down: `starting` says a start in place of the restart, for whoever draws it", async () => {
  const { find } = await mount(Curtain, { state: "down", starting: true });
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Debussy démarre…");
});

const KEPT_SCENE = '<svg class="curtain__layer" viewBox="0 0 480 300" style="--sk-x:0;--sk-y:0;--sk-w:480;--sk-h:300" aria-hidden="true"><path class="curtain__moon" d="M1 1h4"/></svg>\n';
const kept = (scene: string | null) => ({ v: 1 as const, scene, name: "Medicis", version: "1.0", language: "fr" });

test("a kept scene is drawn in the world, in place of the lake", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: kept(KEPT_SCENE) });
  const world = find(".curtain__world")!;
  assert.ok(world.querySelector(".curtain__moon"));
  assert.ok(!world.innerHTML.includes("curtain-dhaze-1"));
});

test("kept null, or a kept lake, draws the lake", async () => {
  for (const k of [null, kept(null)]) {
    const { find } = await mount(Curtain, { state: "down", kept: k });
    assert.ok(find(".curtain__world")!.innerHTML.includes("curtain-dhaze-1"));
  }
});

test("a kept scene that is not wholly of the language is never drawn", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: kept("<script>alert(1)</script>") });
  assert.equal(find("script"), null);
  assert.ok(find(".curtain__world")!.innerHTML.includes("curtain-dhaze-1"));
});

const KEPT = { v: 1, scene: null, name: "Medicis", version: "0.4.2", language: "fr" };

test("a kept instance: the status names it, the word is its name, and the mention sits under the rule", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: KEPT });
  assert.equal(find("[data-test=curtain] .curtain__status")!.textContent, "Medicis redémarre…");
  assert.equal(find("[data-test=curtain] [role=status]")!.textContent, "Medicis redémarre…");
  assert.ok(find("[data-test=curtain] .curtain__word path"));
  assert.equal(find("[data-test=curtain] .curtain__word use"), null);
  assert.match(find("[data-test=curtain] .curtain__by")!.textContent!, /propulsé par Debussy v0\.4\.2/);
});

test("a kept instance, starting: « Medicis démarre… »", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: KEPT, starting: true });
  assert.equal(find("[data-test=curtain] [role=status]")!.textContent, "Medicis démarre…");
});

test("no instance: Debussy in the status, the word « debussy », neither mention nor name", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: null });
  assert.equal(find("[role=status]")!.textContent, "Debussy redémarre…");
  assert.ok(find(".curtain__word use"));
  assert.equal(find(".curtain__by"), null);
  assert.equal(find(".curtain__name"), null);
});

test("a name too long for pixels is text, escaped, by the Vue drawing too", async () => {
  const { find } = await mount(Curtain, { state: "down", kept: { ...KEPT, name: "<i>a-very-long-instance-name" } });
  assert.equal(find(".curtain__name")!.textContent, "<i>a-very-long-instance-name");
  assert.equal(find(".curtain__name i"), null);
});

test("failed: the alert and the failed cartouche name the instance, with the mention", async () => {
  const { find } = await mount(Curtain, { state: "failed", kept: KEPT });
  const failed = find("[data-test=curtain-failed]")!;
  assert.match(failed.querySelector("[role=alert]")!.textContent!, /^Medicis ne répond pas\.$/);
  assert.ok(failed.querySelector(".curtain__word path"));
  assert.match(failed.querySelector(".curtain__by")!.textContent!, /propulsé par Debussy v0\.4\.2/);
});

const link = (root: Element | null) => root?.querySelector<HTMLAnchorElement>("a[data-test=curtain-listen]") ?? null;

test("down: the listening line is in the waiting cartouche, and nothing of Spotify is loaded", async () => {
  const { find } = await mount(Curtain, { state: "down" });
  const a = find("[data-test=curtain] .curtain__cartouche a[data-test=curtain-listen]") as HTMLAnchorElement;
  assert.equal(a.getAttribute("href"), "https://open.spotify.com/track/06FOI8vMw8ch8oNmWssBsi");
  assert.equal(document.querySelector("iframe"), null);
  assert.equal([...document.querySelectorAll("[src]")].filter((e) => /spotify\.com/.test(e.getAttribute("src")!)).length, 0);
});

test("failed: the listening line follows « Réessayer », which keeps the focus", async () => {
  const { find } = await mount(Curtain, { state: "failed" });
  const retry = find("[data-test=curtain-retry]")!;
  const a = link(find("[data-test=curtain-failed]"))!;
  assert.ok(a, "the failed cartouche holds the line");
  assert.ok(retry.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING);
  assert.ok(document.activeElement === retry);
  assert.equal(document.querySelector("iframe"), null);
});

test("the line is the same under its two writings: the string's (down) and Vue's (failed)", async () => {
  const down = await mount(Curtain, { state: "down" });
  const a = link(down.find("[data-test=curtain]"))!;
  const mine = { href: a.href, target: a.target, rel: a.rel, text: a.textContent, d: a.querySelector("path")!.getAttribute("d"), hidden: a.querySelector(".curtain__hidden")!.textContent };
  down.unmount();
  const failed = await mount(Curtain, { state: "failed" });
  const b = link(failed.find("[data-test=curtain-failed]"))!;
  assert.deepEqual({ href: b.href, target: b.target, rel: b.rel, text: b.textContent, d: b.querySelector("path")!.getAttribute("d"), hidden: b.querySelector(".curtain__hidden")!.textContent }, mine);
  failed.unmount();
});

type Query = { matches: boolean; addEventListener: (e: string, f: () => void) => void; removeEventListener: (e: string, f: () => void) => void };
function window_(matches: boolean) {
  const was = window.matchMedia;
  const asked: string[] = [];
  const listeners = new Set<() => void>();
  const query: Query = { matches, addEventListener: (_, f) => listeners.add(f), removeEventListener: (_, f) => listeners.delete(f) };
  window.matchMedia = ((q: string) => { asked.push(q); return query; }) as never;
  return { asked, listeners, resize: async (now: boolean) => { query.matches = now; for (const f of [...listeners]) f(); await nextTick(); }, restore: () => { window.matchMedia = was; } };
}
/** The embed announces itself: a message from Spotify's origin, from the iframe's window (happy-dom loads none: one is stood in). */
const ready = (frame: Element) => {
  const w = {};
  Object.defineProperty(frame, "contentWindow", { value: w, configurable: true });
  const event = new MessageEvent("message", { origin: "https://open.spotify.com", data: { type: "ready" } });
  Object.defineProperty(event, "source", { value: w });
  window.dispatchEvent(event);
};
const inRoom = async (matches: boolean, run: (w: ReturnType<typeof window_>) => Promise<void>) => { const w = window_(matches); try { await run(w); } finally { w.restore(); } };

test("up, with room: the music cartouche follows the door in the DOM, and the focus order is the field, the button, then the player", async () => {
  await inRoom(true, async (w) => {
    const { find, unmount } = await mount(Curtain, { state: "up" }, { default: () => [h("input", { "data-test": "in" }), h("button", { "data-test": "go" })] });
    await nextTick();
    assert.deepEqual(w.asked, [ROOM]);
    const music = find(".curtain-music")!;
    assert.ok(find(".curtain-door")!.compareDocumentPosition(music) & Node.DOCUMENT_POSITION_FOLLOWING);
    const [input, go, frame] = [find("[data-test=in]")!, find("[data-test=go]")!, find("iframe")!];
    assert.ok(input.compareDocumentPosition(go) & Node.DOCUMENT_POSITION_FOLLOWING);
    assert.ok(go.compareDocumentPosition(frame) & Node.DOCUMENT_POSITION_FOLLOWING);
    assert.equal(music.querySelector("[autofocus], [tabindex]:not([tabindex='0']):not([tabindex^='-'])"), null);
    assert.equal(find(".curtain-door a[data-test=curtain-listen]"), null, "the door holds no line when the player is there");
    unmount();
  });
});

test("up, with no room: no player, no iframe, nothing asked of Spotify; the listening line is in the door's cartouche, after the form", async () => {
  await inRoom(false, async () => {
    const { find, unmount } = await mount(Curtain, { state: "up" }, { default: () => [h("input", { "data-test": "in" }), h("button", { "data-test": "go" })] });
    await nextTick();
    assert.equal(find(".curtain-music"), null);
    assert.equal(document.querySelector("iframe"), null);
    assert.equal([...document.querySelectorAll("[src]")].filter((e) => /spotify\.com/.test(e.getAttribute("src")!)).length, 0);
    const a = find(".curtain-door a[data-test=curtain-listen]")!;
    assert.equal(a.getAttribute("href"), "https://open.spotify.com/track/06FOI8vMw8ch8oNmWssBsi");
    assert.ok(find("[data-test=go]")!.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING);
    unmount();
  });
});

test("the player mounts and unmounts as the window gains or loses its room, and each return starts unready", async () => {
  await inRoom(false, async (w) => {
    const { find, unmount } = await mount(Curtain, { state: "up" });
    assert.equal(find(".curtain-music"), null);
    await w.resize(true);
    assert.ok(find(".curtain-music iframe"));
    assert.equal(find(".curtain-door a[data-test=curtain-listen]"), null);
    ready(find("iframe")!);
    await nextTick();
    assert.equal(find(".curtain-music")!.getAttribute("data-ready"), "");
    await w.resize(false);
    assert.equal(find(".curtain-music"), null);
    assert.equal(document.querySelector("iframe"), null);
    assert.ok(find(".curtain-door a[data-test=curtain-listen]"));
    await w.resize(true);
    assert.equal(find(".curtain-music")!.hasAttribute("data-ready"), false);
    unmount();
    assert.equal(w.listeners.size, 0, "the listener goes with the curtain");
  });
});

test("down and failed: no music cartouche, no iframe, whatever the room", async () => {
  await inRoom(true, async () => {
    for (const state of ["down", "failed"] as const) {
      const { find, unmount } = await mount(Curtain, { state });
      assert.equal(find(".curtain-music"), null);
      assert.equal(document.querySelector("iframe"), null);
      unmount();
    }
  });
});

test("up, down, up: the music comes back unready", async () => {
  await inRoom(true, async () => {
    const { find, set, unmount } = await mount(Curtain, { state: "up" });
    ready(find("iframe")!);
    await nextTick();
    assert.equal(find(".curtain-music")!.getAttribute("data-ready"), "");
    await set({ state: "down" });
    assert.equal(find(".curtain-music"), null);
    await set({ state: "up" });
    assert.equal(find(".curtain-music")!.hasAttribute("data-ready"), false);
    unmount();
  });
});

// The animations of a drawing, stood in (happy-dom runs none): one per `.curtain` node, so that a rewritten drawing has new ones, not started.
async function animated(scene: number | null | "played", run: (of: (root: Element | null) => number | null) => Promise<void>) {
  const all = new WeakMap<Element, { startTime: number | null }[]>();
  const proto = HTMLElement.prototype as unknown as { getAnimations?: () => unknown };
  const was = proto.getAnimations;
  proto.getAnimations = function (this: Element) {
    const node = this.matches(".curtain") ? this : this.querySelector(".curtain")!;
    if (!all.has(node)) all.set(node, [{ startTime: null }]);
    return all.get(node)!;
  };
  // What is already on screen: the door's scene, inside the application.
  const app = document.createElement("div");
  app.id = "__nuxt";
  app.innerHTML = '<div class="curtain" data-test="curtain"></div>';
  document.body.append(app);
  all.set(app.firstElementChild!, scene === "played" ? [] : [{ startTime: scene }]);   // played: finished, the browser lists it no more
  try { await run((root) => (root as HTMLElement).getAnimations()[0]!.startTime as number | null); } finally { proto.getAnimations = was; app.remove(); }
}

test("hub: it takes over the scene already on screen, the door's, so the moon does not rise again", async () => {
  await animated(400, async (start) => {
    const { find, unmount } = await mount(Curtain, { state: "hub" });
    assert.equal(start(find(".curtain")), 400);
    unmount();
  });
});

test("hub: a rewritten drawing (the instance's name read after the mount) keeps the start", async () => {
  await animated(400, async (start) => {
    const { find, set, unmount } = await mount(Curtain, { state: "hub", kept: null });
    const before = find(".curtain");
    await set({ kept: KEPT });
    await nextTick();
    assert.notEqual(find(".curtain"), before, "the drawing was written again");
    assert.equal(start(find(".curtain")), 400);
    unmount();
  });
});

test("hub: a scene without a loop, all played, is not played again", async () => {
  await animated("played", async (start) => {
    const { find, unmount } = await mount(Curtain, { state: "hub" });
    assert.equal(start(find(".curtain")), 0);
    unmount();
  });
});

test("down: nothing is taken from a scene of the application, so « longer than usual » waits its turn", async () => {
  await animated(400, async (start) => {
    const { find, unmount } = await mount(Curtain, { state: "down" });
    assert.equal(start(find(".curtain-host__drawing .curtain")), null);
    unmount();
  });
});
