import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import { SIGNS, hubOf, type Hub, type Landmark } from "../../utils/hub.ts";
import type { NavItem } from "../../utils/nav.ts";
import CurtainHub from "./CurtainHub.vue";

const item = (id: string, more: Partial<NavItem> = {}): NavItem => ({ id, to: `/${id}`, match: `/${id}`, label: id, icon: "i-lucide-box", ...more });
const HUNG: Record<string, Landmark> = { home: "house", "board-a": "bank", "board-b": "bank" };
const HUB: Hub = hubOf([{ id: "s", items: [item("home", { badge: 3, badgeLabel: "3 à votre main", badgeTone: "warn", keys: ["g h"] }), item("board-a", { badge: 2 }), item("board-b", { paused: true })] }],
  [item("instance")], (i) => HUNG[i.id]);
const LAYER = '<svg class="curtain__layer" viewBox="0 0 1 1" style="--sk-x:0;--sk-y:0;--sk-w:1;--sk-h:1" aria-hidden="true"><path class="curtain__ink" d="M0 0.5h1"/></svg>';

test("closed: nothing is drawn", async () => {
  const { find } = await mount(CurtainHub, { open: false, hub: HUB });
  assert.equal(find("[data-test=curtain-hub]"), null);
});

test("open: a dialog over the curtain, which runs as for the door, its waiting cartouche gone", async () => {
  const { find } = await mount(CurtainHub, { open: true, hub: HUB });
  const hub = find("[data-test=curtain-hub]")!;
  assert.equal(hub.getAttribute("role"), "dialog");
  assert.equal(hub.getAttribute("aria-modal"), "true");
  assert.equal(hub.getAttribute("aria-label"), "Le lac : où aller");
  assert.equal(hub.querySelector(".curtain-host")!.getAttribute("data-state"), "hub");
  assert.equal(hub.querySelector(".curtain-door, .curtain-failed"), null);
});

test("each sign hangs on its landmark, in pixels of the lake, its entries as links with their count, their word or their key", async () => {
  const { find } = await mount(CurtainHub, { open: true, hub: HUB });
  const house = find("[data-test=hub-house]") as HTMLElement;
  assert.equal(house.style.getPropertyValue("--sk-hub-x"), "212");
  assert.equal(house.style.getPropertyValue("--sk-hub-y"), "277");
  assert.equal(house.dataset.side, "up");
  const home = find("[data-test=hub-link-home]")!;
  assert.equal(home.getAttribute("href"), "/home");
  assert.equal(home.querySelector(".hub__note")!.textContent, "3 à votre main");
  assert.equal(home.querySelector(".hub__note")!.getAttribute("data-tone"), "warn");
  assert.deepEqual([...home.querySelectorAll("kbd")].map((k) => k.textContent), ["G", "H"]);
  const bank = find("[data-test=hub-bank]") as HTMLElement;
  assert.ok(bank.hasAttribute("data-end"));
  assert.deepEqual([...bank.querySelectorAll("a")].map((a) => a.querySelector(".hub__note")?.textContent), ["2", "en pause"]);
  assert.equal(find("[data-test=hub-link-board-b]")!.hasAttribute("data-paused"), true);
});

test("the link of the page shown says it is the current one, on a sign as on the shore", async () => {
  const { findAll } = await mount(CurtainHub, { open: true, hub: HUB });
  const links = findAll("a[data-test^=hub-link-]");
  assert.equal(links.length, 4);
  assert.deepEqual(links.filter((a) => a.getAttribute("aria-current-value") !== "page"), []);
});

test("the legend offers to resume where the Director was, and holds the shore, nothing else", async () => {
  const { find } = await mount(CurtainHub, { open: true, hub: HUB, kept: { scene: null, name: "atelier", version: "1.0.0" }, here: "Carte 128" });
  const legend = find(".hub__legend")!;
  assert.equal(legend.querySelector(".curtain__word, .curtain__name, .hub__hint"), null);
  assert.equal(find("[data-test=hub-resume] .hub__note")!.textContent, "Carte 128");
  assert.equal(find("[data-test=hub-link-instance]")!.closest(".hub__legend"), legend);
});

function windowShows(matches: boolean) {
  const was = window.matchMedia, asked: string[] = [], listeners = new Set<() => void>();
  const query = { matches, addEventListener: (_: string, f: () => void) => listeners.add(f), removeEventListener: (_: string, f: () => void) => listeners.delete(f) };
  window.matchMedia = ((q: string) => { asked.push(q); return query; }) as never;
  return { asked, resize: async (now: boolean) => { query.matches = now; for (const f of [...listeners]) f(); await nextTick(); }, restore: () => { window.matchMedia = was; } };
}

test("the signs hang on the lake where the window shows every landmark, and stand in a column elsewhere or on the instance's own scene", async () => {
  const w = windowShows(true);
  try {
    const lake = await mount(CurtainHub, { open: true, hub: HUB });
    const hub = lake.find("[data-test=curtain-hub]")!;
    assert.ok(w.asked.includes(SIGNS));
    assert.equal(hub.hasAttribute("data-hung"), true);
    await w.resize(false);
    assert.equal(hub.hasAttribute("data-hung"), false);
    const own = await mount(CurtainHub, { open: true, hub: HUB, kept: { scene: LAYER, name: "atelier" } });
    await w.resize(true);
    assert.equal(own.find("[data-test=curtain-hub]")!.hasAttribute("data-hung"), false);
  } finally { w.restore(); }
});

test("the first sign has the focus, the arrows walk the links and come round, and the focus goes back where it was on closing", async () => {
  const outside = document.createElement("button");
  document.body.append(outside);
  outside.focus();
  const { find, set } = await mount(CurtainHub, { open: true, hub: HUB });
  await nextTick();
  const focused = () => (document.activeElement as HTMLElement).dataset.test;
  assert.equal(focused(), "hub-link-home");
  const press = (key: string) => document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  press("ArrowRight");
  assert.equal(focused(), "hub-link-board-a");
  press("ArrowLeft"); press("ArrowLeft");
  assert.equal(focused(), "hub-link-instance", "from the first, the last: the legend's");
  press("ArrowUp");
  assert.equal(focused(), "hub-resume");
  assert.ok(find("[data-test=curtain-hub]"));
  set({ open: false });
  await nextTick();
  assert.equal(document.activeElement, outside);
  outside.remove();
});

test("Escape, Resume or a click on the scene put it away; a click on a tag or the legend does not", async () => {
  const { find, emitted } = await mount(CurtainHub, { open: true, hub: HUB });
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "a" }));
  (find(".hub__legend") as HTMLElement).click();
  (find("[data-test=hub-bank] .hub__tag") as HTMLElement).click();
  assert.equal(emitted["update:open"], undefined);
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  (find("[data-test=hub-resume]") as HTMLElement).click();
  (find(".curtain-host__drawing") as HTMLElement).click();
  assert.deepEqual(emitted["update:open"], [[false], [false], [false]]);
});

test("closed: Escape is not listened to", async () => {
  const { emitted } = await mount(CurtainHub, { open: false, hub: HUB });
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  assert.equal(emitted["update:open"], undefined);
});

const focusedTest = () => (document.activeElement as HTMLElement).dataset.test;

test("opened on a page asked for: Resume has the focus, the first sign the openings after", async () => {
  const { set } = await mount(CurtainHub, { open: true, hub: HUB, resume: true });
  await nextTick();
  assert.equal(focusedTest(), "hub-resume");
  await set({ open: false });
  await set({ open: true });
  await nextTick();
  assert.equal(focusedTest(), "hub-link-home");
});

test("a link to the page already there, or to the section it is in, puts the lake away; another one is left to the router", async () => {
  const { find, emitted } = await mount(CurtainHub, { open: true, hub: HUB });
  for (const link of ["home", "board-a"]) find(`[data-test=hub-link-${link}]`)!.addEventListener("click", (e) => e.preventDefault());   // the router's part: happy-dom would follow the link at once
  const click = (id: string) => (find(`[data-test=hub-link-${id}] .hub__label`) as HTMLElement).click();
  try {
    window.history.replaceState(null, "", "/homeward");
    click("home");
    click("board-a");
    assert.equal(emitted["update:open"], undefined);
    window.history.replaceState(null, "", "/home?vue=x");
    click("home");
    window.history.replaceState(null, "", "/home/first-tab");   // the section redirects back here: no route moves
    click("home");
    assert.deepEqual(emitted["update:open"], [[false], [false]]);
  } finally { window.history.replaceState(null, "", "/"); }
});
