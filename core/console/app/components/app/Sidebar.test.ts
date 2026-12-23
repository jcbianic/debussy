import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { mount } from "../../../test/mount.ts";
import { HOME_NAV } from "../../utils/nav.ts";
import Sidebar from "./Sidebar.vue";

const props = (brand: Brand, o: Record<string, unknown> = {}) => ({ sections: [], brand, path: "/", collapsed: false, narrow: false, open: false, ...o });

test("the brand is whom the console runs for: its name, its logo, the word under it", async () => {
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: "/api/instance/icon?v=1", by: "Debussy" }));
  assert.equal(find("[data-test=brand-name]")!.textContent, "Démo");
  assert.equal(find("[data-test=brand]")!.getAttribute("aria-label"), "Démo, accueil");
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/api/instance/icon?v=1");
  assert.equal(find(".rail__who small")!.textContent, "Debussy");
});

test("Debussy's logo stands for a missing icon, and for one that does not load until another is given", async () => {
  const { find, set } = await mount(Sidebar, props({ name: "Debussy", logo: null, by: "console" }));
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/debussy-mark.svg");
  await set({ brand: { name: "Démo", logo: "/api/instance/icon?v=1", by: "Debussy" } });
  find("[data-test=brand-logo]")!.dispatchEvent(new Event("error"));
  await set({});
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/debussy-mark.svg");
  await set({ brand: { name: "Démo", logo: "/api/instance/icon?v=2", by: "Debussy" } });
  assert.equal(find("[data-test=brand-logo]")!.getAttribute("src"), "/api/instance/icon?v=2");
});

test("folded, the logo alone", async () => {
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: null, by: "Debussy" }, { collapsed: true }));
  assert.equal(find("[data-test=brand-name]"), null);
});

test("the fold's tooltip says the shortcut the keymap binds to it", async () => {
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: null, by: "Debussy" }, { foldKeys: ["meta", "b"] }));
  assert.equal(find(".rail__brand [data-kbds]")!.getAttribute("data-kbds"), "meta b");
});

const entry = (id: string, more: Record<string, unknown> = {}) => ({ id, to: `/${id}`, label: id, icon: "i-lucide-kanban", match: `/${id}`, ...more });
const brand = { name: "Démo", logo: null, by: "Debussy" };

test("a group of entries has its heading, two unnamed groups a rule between them, and an entry its tag", async () => {
  const items = [entry("a", { heading: "Inklyne" }), entry("b"), entry("c", { divider: true, tag: "self" })];
  const { find } = await mount(Sidebar, props(brand, { sections: [{ id: "x", label: "X", items }] }));
  assert.equal(find("[data-test=nav-a-heading]")!.textContent, "Inklyne");
  assert.equal(find("[data-test=nav-b-heading]"), null);
  assert.ok(find("[data-test=nav-c-divider]"));
  assert.equal(find("[data-test=nav-c-tag]")!.textContent, "self");
});

test("folded, a heading gives way to a rule: its words have no room, the groups stay apart", async () => {
  const { find } = await mount(Sidebar, props(brand, { sections: [{ id: "x", label: "X", items: [entry("a", { heading: "Inklyne" })] }], collapsed: true }));
  assert.equal(find("[data-test=nav-a-heading]"), null);
  assert.ok(find("[data-test=nav-a-divider]"));
});

const sections = [{ id: "boards", label: "Boards", items: [entry("a"), entry("b")] }, { id: "operation", label: "Opération", items: [entry("c")] }];

test("a section has its header, its entries under it, in the order given, all in one navigation", async () => {
  const { find, findAll } = await mount(Sidebar, props(brand, { sections }));
  assert.equal(find("[data-test=nav-section-boards]")!.textContent, "Boards");
  assert.equal(find("[data-test=nav-section-operation]")!.textContent, "Opération");
  assert.equal(findAll("nav").length, 1);
  assert.deepEqual(findAll("[data-test^=nav-section-], .rail__link").map((e) => e.getAttribute("data-test")), ["nav-section-boards", "nav-a", "nav-b", "nav-section-operation", "nav-c"]);
});

test("folded, a header keeps its words for a screen reader (the rule is the style's), and the brand's name stays out", async () => {
  const { find } = await mount(Sidebar, props(brand, { sections, collapsed: true }));
  assert.equal(find("[data-test=nav-section-boards]")!.textContent, "Boards");
  assert.equal(find("[data-test=brand-name]"), null);
});

test("a section without a label draws no header, and its entries come first", async () => {
  const { findAll } = await mount(Sidebar, props(brand, { sections: [{ id: "home", items: [entry("home")] }, ...sections] }));
  assert.equal(findAll("[data-test=nav-section-home]").length, 0);
  assert.deepEqual(findAll("[data-test^=nav-section-], .rail__link").map((e) => e.getAttribute("data-test")), ["nav-home", "nav-section-boards", "nav-a", "nav-b", "nav-section-operation", "nav-c"]);
});

const click = (el: Element | null, init: MouseEventInit = {}) => el!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, ...init }));
const drawer = { narrow: true, open: true };

test("in the drawer, choosing a link closes it, the current page's too, and the brand's", async () => {
  const items = [entry("home", { to: "/", match: "/" }), entry("a")];
  const { find, emitted } = await mount(Sidebar, props(brand, { sections: [{ id: "home", items }], path: "/", ...drawer }));
  find("[data-test=nav-home]")!.addEventListener("click", (e) => e.preventDefault());   // the test document does not navigate
  find("[data-test=brand]")!.addEventListener("click", (e) => e.preventDefault());
  click(find("[data-test=nav-home]"));
  assert.equal(emitted.close?.length, 1);
  click(find("[data-test=brand]"));
  assert.equal(emitted.close?.length, 2);
});

test("wide, a link closes nothing; nor does a modified click, a button, or a click outside a link", async () => {
  const wide = await mount(Sidebar, props(brand, { sections, narrow: false, open: false }));
  wide.find("[data-test=nav-a]")!.addEventListener("click", (e) => e.preventDefault());
  click(wide.find("[data-test=nav-a]"));
  assert.equal(wide.emitted.close, undefined);

  const items = [entry("a"), entry("b", { paused: true })];
  const { find, emitted } = await mount(Sidebar, props(brand, { sections: [{ id: "x", label: "X", items }], ...drawer }));
  find("[data-test=nav-a]")!.addEventListener("click", (e) => e.preventDefault());
  click(find("[data-test=nav-a]"), { metaKey: true });
  click(find("[data-test=nav-a]"), { button: 1 });
  click(find(".rail__nav"));
  click(find("[data-test=nav-b-resume]"));
  assert.equal(emitted.close, undefined);
  assert.deepEqual(emitted.resume, [["b"]]);
});

test("the Home's link wears the hand as a warn badge, which a screen reader hears in words", async () => {
  const sections = [{ id: "home", items: [{ ...HOME_NAV, label: "Accueil", badge: 3, badgeTone: "warn", badgeLabel: "3 à traiter" }] }];
  const { find } = await mount(Sidebar, props({ name: "Démo", logo: null, by: "Debussy" }, { sections }));
  assert.equal(find("[data-test=nav-home-badge]")!.getAttribute("data-tone"), "warn");
  assert.equal(find("[data-test=nav-home-badge]")!.textContent, "33 à traiter", "the figure, then its words for a screen reader");
});

test("561 the drawer (narrow) is drawn whole whatever the fold, and keeps its cross; wide, the fold still shows icons and its button", async () => {
  const items = [{ id: "main", label: "Principal", items: [entry("home")] }] as unknown as NavSection[];
  const drawer = await mount(Sidebar, props(brand, { sections: items, collapsed: true, narrow: true, open: true }));
  assert.equal(drawer.find("[data-test=brand-name]")!.textContent, "Démo", "a drawer folded for room still names the brand");
  assert.ok(drawer.find(".rail__text"), "and still says its links");
  assert.equal(drawer.find("#rail")!.hasAttribute("data-slim"), false);
  assert.equal(drawer.find(".rail__fold")!.getAttribute("aria-label"), "Fermer la navigation");
  const wide = await mount(Sidebar, props(brand, { sections: items, collapsed: true, narrow: false }));
  assert.equal(wide.find("[data-test=brand-name]"), null);
  assert.equal(wide.find(".rail__text"), null);
  assert.ok(wide.find("#rail")!.hasAttribute("data-slim"));
});

test("the shell and the sidebar wear no attribute on which Nuxt UI hangs every child of an element: a fold would style the whole page again", () => {
  const read = (path: string, at = import.meta.url) => readFileSync(new URL(path, at), "utf8");
  const themes = new URL("../../../.nuxt/ui/", import.meta.url);
  const theirs = new Set(readdirSync(themes).flatMap((name) => [...read(name, themes.href).matchAll(/((?:data-\[[^\]]+\]:)+)\*{1,2}:/g)].flatMap((m) => [...m[1]!.matchAll(/data-\[([a-z-]+)/g)].map((a) => `data-${a[1]}`))));
  assert.ok(theirs.has("data-collapsed"), "the toasts no longer hang their children on it: read the theme again");
  const ours = [["../../layouts/default.vue", "shell"], ["Sidebar.vue", "rail"]].flatMap(([file, name]) => [...read(file!).match(new RegExp(`class="${name}"[^>]*`))![0].matchAll(/:(data-[a-z-]+)=/g)].map((m) => m[1]!));
  assert.deepEqual(ours, ["data-slim", "data-slim", "data-drawer"], "the shell's, then the sidebar's");
  assert.deepEqual(ours.filter((a) => theirs.has(a)), []);
});

test("going from an entry to another draws again those two alone, not the others", async () => {
  const items = ["a", "b", "c", "d"].map((id) => entry(id));
  const { find, set, updates } = await mount(Sidebar, props(brand, { sections: [{ id: "x", label: "X", items }], path: "/a" }));
  updates();
  await set({ path: "/c" });
  assert.equal(find("[data-test=nav-c]")!.getAttribute("aria-current"), "page");
  assert.equal(find("[data-test=nav-a]")!.getAttribute("aria-current"), null);
  assert.equal(updates().RailLink, 2);
});
