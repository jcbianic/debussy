import { test } from "node:test";
import assert from "node:assert/strict";
import { goId } from "./keys.ts";
import { HOME_NAV, isCurrent, navItems, parentPath, resolveCrumbs, shapeCrumbs, type NavSection } from "./nav.ts";

test("crumbs keep their fixed labels and take a param's value from the route", () => {
  const specs = [{ label: "Sessions", to: "/sessions" }, { param: "name" }];
  assert.deepEqual(resolveCrumbs(specs, { name: "demo" }), [{ label: "Sessions", to: "/sessions" }, { label: "demo" }]);
});

test("a param's crumb says the name its page gives the value, when it gives one (a session's page: its id, its name)", () => {
  const specs = [{ label: "Sessions", to: "/sessions" }, { param: "key" }];
  assert.deepEqual(resolveCrumbs(specs, { key: "0b6a" }, { "0b6a": "demo" }), [{ label: "Sessions", to: "/sessions" }, { label: "demo" }]);
  assert.deepEqual(resolveCrumbs(specs, { key: "1c7f" }, { "0b6a": "demo" })[1], { label: "1c7f" });
});

test("a crumb's link takes the route's params named in brackets", () => {
  const specs = [{ param: "board", to: "/boards/[board]" }, { param: "id" }];
  assert.deepEqual(resolveCrumbs(specs, { board: "le flux", id: "3" }), [{ label: "le flux", to: "/boards/le%20flux" }, { label: "3" }]);
});

test("a missing param reads empty, a repeated one is joined, no spec gives no crumb", () => {
  assert.deepEqual(resolveCrumbs([{ param: "x" }], {}), [{ label: "" }]);
  assert.deepEqual(resolveCrumbs([{ param: "p" }], { p: ["a", "b"] }), [{ label: "a/b" }]);
  assert.deepEqual(resolveCrumbs(undefined, {}), []);
});

test("an entry is current on its path and below it, not on a mere prefix", () => {
  const sessions = { match: "/sessions" };
  assert.equal(isCurrent(sessions, "/sessions"), true);
  assert.equal(isCurrent(sessions, "/sessions/demo"), true);
  assert.equal(isCurrent(sessions, "/sessionsx"), false);
  assert.equal(isCurrent(sessions, "/cards"), false);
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
  assert.deepEqual(shapeCrumbs([{ label: "debussy", to: "/boards/debussy" }, { label: "19" }]), [{ label: "Accueil", to: "/", home: true }, { label: "Debussy", to: "/boards/debussy" }, { label: "19" }]);
  assert.deepEqual(shapeCrumbs([{ label: "Accueil" }]), [{ label: "Accueil" }]);
  assert.deepEqual(shapeCrumbs([]), []);
});

test("up from a first-level page leads to the home", () => {
  assert.equal(parentPath(shapeCrumbs([{ label: "Observabilité" }])), "/");
});
