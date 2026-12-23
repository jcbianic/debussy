import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import RailLink from "./RailLink.vue";

const item: NavItem = { id: "instance", to: "/instance", match: "/instance", label: "Debussy dev", icon: "i-lucide-box", hint: "ab12cd3", tag: "dev", badge: 2 };

test("it shows the label, its hint, the tag and the badge; folded, the icon, the tag and the badge alone", async () => {
  const { find, set } = await mount(RailLink, { item, path: "/", collapsed: false });
  const a = find("[data-test=nav-instance]")!;
  assert.equal(a.getAttribute("href"), "/instance");
  assert.equal(find("[data-test=nav-instance-hint]")!.textContent, "ab12cd3");
  assert.equal(find("[data-test=nav-instance-tag]")!.textContent, "dev");
  assert.equal(a.getAttribute("aria-current"), null);
  await set({ collapsed: true, path: "/instance" });
  assert.equal(find("[data-test=nav-instance]")!.getAttribute("aria-current"), "page");
  assert.equal(find("[data-test=nav-instance-hint]"), null);
  assert.equal(find("[data-test=nav-instance-tag]")!.textContent, "dev");
});

test("folded, its accessible name is its label then what its badge counts, and the tooltip says the same (UX 100)", async () => {
  const plan = { ...item, id: "plan", label: "Planification", hint: undefined, tag: undefined, badge: 6, badgeLabel: "6 en attente" };
  const { find, set } = await mount(RailLink, { item: plan, path: "/", collapsed: true });
  assert.equal(find("[data-test=nav-plan]")!.getAttribute("aria-label"), "Planification, 6 en attente");
  assert.equal(find("[data-test=nav-plan]")!.getAttribute("delay-duration"), null, "the tooltip's delay is not the link's");
  find("[data-test=nav-plan]")!.dispatchEvent(Object.assign(new Event("pointerenter"), { pointerType: "mouse", buttons: 0 }));
  await nextTick();
  assert.equal(find("[data-kbds]")!.getAttribute("data-tip"), "Planification, 6 en attente");
  await set({ item: { ...plan, badge: undefined, badgeLabel: undefined } });
  assert.equal(find("[data-test=nav-plan]")!.getAttribute("aria-label"), "Planification");
  await set({ item: plan, collapsed: false });
  assert.equal(find("[data-test=nav-plan]")!.getAttribute("aria-label"), null, "unfolded, its text names it");
});

test("no tag, no chip", async () => {
  const { find } = await mount(RailLink, { item: { ...item, tag: undefined }, path: "/", collapsed: false });
  assert.equal(find("[data-test=nav-instance-tag]"), null);
});

test("a pipeline is a bar of segments as wide as their cards, said in words; folded, no bar", async () => {
  const pipeline = [{ id: "a", label: "Cadrage", n: 2, progress: 0 }, { id: "b", label: "Build", n: 0, progress: 50 }, { id: "c", label: "Fin", n: 1, progress: 100 }];
  const { find, findAll, set } = await mount(RailLink, { item: { ...item, pipeline }, path: "/", collapsed: false });
  const bar = find("[data-test=nav-instance-pipeline]")!;
  assert.equal(bar.getAttribute("aria-label"), "Cartes par état : Cadrage 2, Build 0, Fin 1");
  assert.equal(findAll("[data-test=nav-instance-pipeline] i").length, 3);
  assert.equal(findAll("[data-test=nav-instance-pipeline] i[data-empty]").length, 1);
  await set({ collapsed: true });
  assert.equal(find("[data-test=nav-instance-pipeline]"), null);
});

test("no pipeline, no bar", async () => {
  const { find } = await mount(RailLink, { item, path: "/", collapsed: false });
  assert.equal(find("[data-test=nav-instance-pipeline]"), null);
});

test("a tint draws the icon on a tile of that colour; without one, the icon alone", async () => {
  const { find, set } = await mount(RailLink, { item: { ...item, icon: "i-lucide-rocket", tint: "teal" }, path: "/", collapsed: false });
  const mark = find("[data-test=nav-instance-mark]")!;
  assert.equal(mark.getAttribute("data-tint"), "teal");
  assert.equal(mark.querySelector("[data-icon]")!.getAttribute("data-icon"), "i-lucide-rocket");
  await set({ item: { ...item, icon: "i-lucide-rocket" } });
  assert.equal(find("[data-test=nav-instance-mark]"), null);
  assert.equal(find("[data-test=nav-instance] > [data-icon]")!.getAttribute("data-icon"), "i-lucide-rocket");
});

test("its tooltip says the shortcut that goes to it, folded or not; unfolded and without one, there is no tooltip", async () => {
  const { find, set } = await mount(RailLink, { item: { ...item, keys: ["g i"] }, path: "/", collapsed: true });
  const enter = async () => { find("[data-test=nav-instance]")!.dispatchEvent(new Event("pointerenter")); await nextTick(); };
  await enter();   // made when a pointer enters the entry (`BaseTip`)
  assert.equal(find("[data-kbds]")!.getAttribute("data-kbds"), "G I");
  await set({ collapsed: false });
  assert.equal(find("[data-kbds]")!.getAttribute("data-kbds"), "G I");
  await set({ item: { ...item, keys: [] } });
  await enter();
  assert.equal(find("[data-tip]"), null);
  assert.ok(find("[data-test=nav-instance]"), "the entry is drawn all the same");
});

test("a paused entry is dimmed and offers to resume, saying which; folded, it is dimmed with no button", async () => {
  const { find, set, emitted } = await mount(RailLink, { item: { ...item, id: "board-flux", paused: true }, path: "/", collapsed: false });
  assert.equal(find(".rail__row")!.hasAttribute("data-paused"), true);
  const button = find("[data-test=nav-board-flux-resume]")!;
  assert.equal(button.getAttribute("aria-label"), "Reprendre Debussy dev");
  button.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.resume, [["board-flux"]]);
  await set({ collapsed: true });
  assert.equal(find("[data-test=nav-board-flux-resume]"), null);
  assert.equal(find(".rail__row")!.hasAttribute("data-paused"), true);
});

test("a live entry has no resume button", async () => {
  const { find } = await mount(RailLink, { item, path: "/", collapsed: false });
  assert.equal(find("[data-test=nav-instance-resume]"), null);
});

test("a badge says what it counts to a screen reader, and wears its tone", async () => {
  const { find, set } = await mount(RailLink, { item: { ...item, hint: "4 cartes", badge: 2, badgeLabel: "2 cartes vous attendent", badgeTone: "warn" }, path: "/", collapsed: false });
  const badge = find("[data-test=nav-instance-badge]")!;
  assert.equal(badge.querySelector(".sr-only")!.textContent, "2 cartes vous attendent");
  assert.equal(badge.getAttribute("data-tone"), "warn");
  await set({ collapsed: true });
  assert.equal(find("[data-test=nav-instance-badge]")!.textContent!.includes("2"), true);
  await set({ item: { ...item, badgeTone: undefined } });
  assert.equal(find("[data-test=nav-instance-badge]")!.getAttribute("data-tone"), null);
});

test("596:N1 the badge and the board's states are drawn only in the browser", async () => {
  const pipeline = [{ id: "a", label: "Cadrage", n: 2, progress: 0 }];
  const { find } = await mount(RailLink, { item: { ...item, pipeline }, path: "/", collapsed: false });
  for (const part of ["badge", "pipeline", "hint"]) assert.ok(find(`[data-test=nav-instance-${part}]`)!.closest("[data-client-only]"), `${part} is under ClientOnly`);
  for (const part of ["tag"]) assert.equal(find(`[data-test=nav-instance-${part}]`)!.closest("[data-client-only]"), null, `${part} is the server's`);
  assert.equal(find("b")!.closest("[data-client-only]"), null);
});

test("596:N4 a hint of the frame is drawn by the server, one of the counts is not", async () => {
  const { find } = await mount(RailLink, { item: { ...item, hint: "définition illisible", framed: true }, path: "/", collapsed: false });
  assert.equal(find("[data-test=nav-instance-hint]")!.closest("[data-client-only]"), null);
});
