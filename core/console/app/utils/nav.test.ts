import { test } from "node:test";
import assert from "node:assert/strict";
import { goId } from "./keys.ts";
import { HOME_NAV, extensionEntries, homeEntry, isCurrent, navItems, navPath, parentPath, resolveCrumbs, shapeCrumbs, type NavSection } from "./nav.ts";
import { tk } from "./i18n.ts";
import { tongueOf } from "../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const OBSERVABILITY = tk("shell.observability.label");
const french = tongueOf("fr");

test("a crumb's label is a key, said in the reader's language, and a param's crumb takes its value from the route", () => {
  const specs = [{ label: OBSERVABILITY, to: "/observability" }, { param: "name" }];
  assert.deepEqual(resolveCrumbs(specs, { name: "demo" }, {}, french), [{ label: "Observabilité", to: "/observability" }, { label: "demo" }]);
  assert.deepEqual(resolveCrumbs(specs, { name: "demo" }, {}, tongueOf("en")), [{ label: "Observability", to: "/observability" }, { label: "demo" }]);
});

test("a label that takes a param says the value inside its text (UX 58)", () => {
  assert.deepEqual(resolveCrumbs([{ label: tk("card.page.crumb"), param: "id" }], { id: "5" }, {}, french), [{ label: "Carte n° 5" }]);
  assert.deepEqual(resolveCrumbs([{ label: tk("card.page.crumb"), param: "id" }], { id: "5" }, {}, tongueOf("en")), [{ label: "Card no. 5" }]);
});

test("a param's crumb says the name its page gives the value, when it gives one (a session's page: its id, its name)", () => {
  const specs = [{ label: OBSERVABILITY, to: "/sessions" }, { param: "key" }];
  assert.deepEqual(resolveCrumbs(specs, { key: "0b6a" }, { "0b6a": "demo" }, french), [{ label: "Observabilité", to: "/sessions" }, { label: "demo" }]);
  assert.deepEqual(resolveCrumbs(specs, { key: "1c7f" }, { "0b6a": "demo" }, french)[1], { label: "1c7f" });
});

test("a crumb's link takes the route's params named in brackets", () => {
  const specs = [{ param: "board", to: "/boards/[board]" }, { param: "id" }];
  assert.deepEqual(resolveCrumbs(specs, { board: "le flux", id: "3" }, {}, french), [{ label: "le flux", to: "/boards/le%20flux" }, { label: "3" }]);
});

test("a missing param reads empty, a repeated one is joined, no spec gives no crumb", () => {
  assert.deepEqual(resolveCrumbs([{ param: "x" }], {}, {}, french), [{ label: "" }]);
  assert.deepEqual(resolveCrumbs([{ param: "p" }], { p: ["a", "b"] }, {}, french), [{ label: "a/b" }]);
  assert.deepEqual(resolveCrumbs(undefined, {}, {}, french), []);
});

test("an entry is current on its path and below it, not on a mere prefix", () => {
  const sessions = { match: "/sessions" };
  assert.equal(isCurrent(sessions, "/sessions"), true);
  assert.equal(isCurrent(sessions, "/sessions/demo"), true);
  assert.equal(isCurrent(sessions, "/sessionsx"), false);
  assert.equal(isCurrent(sessions, "/cards"), false);
});

test("a page that draws its own trail is current where its trail starts: a card, at its own address, is in its board", () => {
  const trail = { path: "/cards/1", crumbs: [{ label: "Le flux", to: "/boards/k7m2qx" }, { label: "Une carte", to: "/cards/1" }, { label: "Journal" }] };
  assert.equal(navPath("/cards/1", trail), "/boards/k7m2qx");
  assert.equal(isCurrent({ match: "/boards/k7m2qx" }, navPath("/cards/1", trail)), true);
  assert.equal(navPath("/cards/2", trail), "/cards/2");
  assert.equal(navPath("/cards/1", { path: "/cards/1", crumbs: [{ label: "Journal" }] }), "/cards/1");
  assert.equal(navPath("/cards/1", null), "/cards/1");
  assert.equal(isCurrent({ match: "/plan" }, navPath("/plan/features/1", { path: "/plan/features/1", crumbs: [{ label: "Planification", to: "/plan?vue=route" }, { label: "Une feature" }] })), true, "the parent's query is no part of its path");
});

test("the home's entry is current on the home alone: every path starts with the root", () => {
  assert.equal(isCurrent(HOME_NAV, "/"), true);
  for (const path of ["/boards/flux", "/instance", "/observability/sessions"]) assert.equal(isCurrent(HOME_NAV, path), false, path);
});

test("the home's command is named, since the root's address makes `go`, the prefix of every other; its shortcut is g h", () => {
  assert.equal(goId("/"), "go");
  assert.equal(HOME_NAV.command, "go.home");
  assert.deepEqual(HOME_NAV.keys, ["g h"]);
});

test("up leads to the nearest crumb above the page that is a link, and nowhere from a page without one", () => {
  assert.equal(parentPath([{ label: "Sessions", to: "/sessions" }, { label: "demo" }]), "/sessions");
  assert.equal(parentPath([{ label: "Instance", to: "/instance" }, { label: "Boards", to: "/instance/boards" }, { label: "flux", to: "/x" }]), "/instance/boards");
  assert.equal(parentPath([{ label: "Observabilité" }, { label: "Machine" }]), null);
  assert.equal(parentPath([{ label: "flux" }]), null);
  assert.equal(parentPath([]), null);
});

test("the sections' entries make one flat list, in the order of the sidebar: what the keymap and the palette go through", () => {
  const item = (id: string) => ({ id, to: `/${id}`, label: id, icon: "i-lucide-box", match: `/${id}` });
  const sections: NavSection[] = [{ id: "boards", label: "Boards", items: [item("a"), item("b")] }, { id: "operation", label: "Opération", items: [item("c")] }];
  assert.deepEqual(navItems(sections).map((i) => i.id), ["a", "b", "c"]);
  assert.deepEqual(navItems([]), []);
});

test("the header's trail starts from the home, and each step starts with a capital", () => {
  assert.deepEqual(shapeCrumbs([{ label: "debussy", to: "/boards/debussy" }, { label: "19" }], FR_TONGUE), [{ label: "Accueil", to: "/", home: true }, { label: "Debussy", to: "/boards/debussy" }, { label: "19" }]);
  assert.deepEqual(shapeCrumbs([{ label: "Accueil" }], FR_TONGUE), [{ label: "Accueil" }]);
  assert.deepEqual(shapeCrumbs([], FR_TONGUE), []);
});

test("a crumb that is a name (a skill's) is shown verbatim, not capitalised", () => {
  const [crumb] = resolveCrumbs([{ param: "name", verbatim: true }], { name: "tdd" }, {}, FR_TONGUE);
  assert.deepEqual(shapeCrumbs([crumb!], FR_TONGUE).at(-1), { label: "tdd", verbatim: true });
});

test("the home is said in the reader's language, and a trail that is only the home is not given it twice", () => {
  const english = tongueOf("en");
  assert.deepEqual(shapeCrumbs([{ label: "debussy", to: "/boards/debussy" }], english), [{ label: "Home", to: "/", home: true }, { label: "Debussy", to: "/boards/debussy" }]);
  assert.deepEqual(shapeCrumbs([{ label: "Home" }], english), [{ label: "Home" }]);
});

test("up from a first-level page leads to the home", () => {
  assert.equal(parentPath(shapeCrumbs([{ label: "Observabilité" }], FR_TONGUE)), "/");
});

test("the Home's entry carries the hand as a warn badge that a screen reader hears in words, and none at 0", () => {
  const home = homeEntry(3, FR_TONGUE);
  assert.deepEqual([home.badge, home.badgeTone, home.badgeLabel, home.label], [3, "warn", "3 à traiter", "Accueil"]);
  assert.equal(homeEntry(0, FR_TONGUE).badge, undefined, "nothing waits: no badge");
  assert.equal(homeEntry(null, FR_TONGUE).badge, undefined, "not read yet: no badge");
  assert.equal(homeEntry(2, tongueOf("en")).badgeLabel, "2 to deal with");
});

const WALK = { extension: "walk", to: "/walk", label: tk("shell.home.title"), icon: "i-lucide-footprints", keys: ["g w"] };
const LOADED = [{ name: "walk", state: "loaded" }, { name: "late", state: "failed" }];

test("an extension's entry shows only when that extension is loaded, said in the reader's language, its keys carried", () => {
  const [entry] = extensionEntries([WALK], LOADED, french);
  assert.deepEqual([entry!.to, entry!.match, entry!.label, entry!.icon, entry!.keys], ["/walk", "/walk", "Accueil", "i-lucide-footprints", ["g w"]]);
  assert.equal(goId(entry!.to), "go.walk");
  assert.deepEqual(extensionEntries([WALK], [{ name: "walk", state: "failed" }], french), []);
  assert.deepEqual(extensionEntries([WALK], [{ name: "walk", state: "off" }], french), []);
  assert.deepEqual(extensionEntries([WALK], undefined, french), [], "not read yet");
  assert.deepEqual(extensionEntries([{ ...WALK, extension: "late" }], LOADED, french), []);
});

test("an entry that leads out of the console is dropped, and so is one whose settings address does", () => {
  assert.deepEqual(extensionEntries([{ ...WALK, to: "https://example.com/" }, { ...WALK, to: "//example.com" }], LOADED, french), []);
  assert.equal(extensionEntries([{ ...WALK, settings: "https://example.com/" }], LOADED, french).length, 0, "an entry with a bad settings address is dropped whole");
  assert.equal(extensionEntries([{ ...WALK, settings: "/walk#settings" }], LOADED, french).length, 1);
});

test("the extensions' entries come between the Home and Planification, in the order declared", () => {
  const items = [homeEntry(null, french), ...extensionEntries([WALK, { ...WALK, extension: "late", to: "/late" }], [...LOADED, { name: "late", state: "loaded" }], french), { ...HOME_NAV, id: "plan", to: "/plan", match: "/plan" }];
  assert.deepEqual(items.map((i) => i.to), ["/", "/walk", "/late", "/plan"]);
});
