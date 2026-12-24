import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Header from "./Header.vue";

const props = ({ crumbs = [{ label: "Sessions" }], ...o }: Record<string, unknown> = {}) => ({ crumbs: () => crumbs, narrow: false, open: false, aside: false, asideOpen: false, ...o });

test("the palette's button shows its shortcut, as the keymap binds it, and opens it", async () => {
  const { find, findAll, emitted } = await mount(Header, props({ paletteKeys: ["meta", "K"] }));
  assert.deepEqual(findAll("[data-test=palette-open] kbd").map((k) => k.textContent), ["meta", "K"]);
  (find("[data-test=palette-open]") as HTMLElement).click();
  assert.deepEqual(emitted.palette, [[]]);
});

test("without a shortcut, the button is there all the same", async () => {
  const { find } = await mount(Header, props());
  assert.equal(find("[data-test=palette-open] kbd"), null);
  assert.ok(find("[data-test=palette-open]"));
});

test("a crumb that leads somewhere says its whole label when the header cuts it, and the last one is the current page", async () => {
  const { find, findAll } = await mount(Header, props({ crumbs: [{ label: "Auto-amélioration", to: "/boards/self" }, { label: "Un titre très long de carte", to: "/boards/self/cards/3" }, { label: "Diff" }] }));
  assert.deepEqual(findAll("nav.crumbs a").map((a) => a.getAttribute("title")), ["Auto-amélioration", "Un titre très long de carte"]);
  assert.equal(find("nav.crumbs [aria-current=page]")?.textContent, "Diff");
});

test("the home step is an icon that says « Accueil » to a screen reader and leads to /", async () => {
  const { find } = await mount(Header, props({ crumbs: [{ label: "Accueil", to: "/", home: true }, { label: "Sessions" }] }));
  const home = find("nav.crumbs [data-test=crumb-home]");
  assert.equal(home?.getAttribute("aria-label"), "Accueil");
  assert.equal(home?.textContent?.trim(), "");
});

test("one button opens what the header says of the machine and the instance, and going elsewhere closes it (UX 108)", async () => {
  const { find, set } = await mount(Header, props());
  const [button, more] = [find("[data-test=status-open]") as HTMLElement, find("#topbar-status")!];
  assert.equal(button.textContent, "État");
  assert.equal(button.getAttribute("aria-expanded"), "false");
  button.click();
  await set({ open: false });
  assert.deepEqual([button.getAttribute("aria-expanded"), more.hasAttribute("data-open")], ["true", true]);
  await set({ crumbs: () => [{ label: "Agents" }] });
  assert.equal(more.hasAttribute("data-open"), false);
});

test("in English, the labels the screen reader hears are in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Header, props({ narrow: true, aside: true }));
    assert.equal(find("#nav-menu")!.getAttribute("aria-label"), "Open the navigation");
    assert.equal(find("nav.crumbs")!.getAttribute("aria-label"), "Breadcrumbs");
    assert.equal(find("[data-test=palette-open]")!.getAttribute("title"), "Commands and keyboard shortcuts");
    assert.equal(find("[data-test=aside-open]")!.getAttribute("aria-label"), "Open the panel");
  });
});

test("it says who this browser's badge is: their name, and their image when they have one", async () => {
  const bare = await mount(Header, props({ director: { name: "alice", face: null } }));
  assert.equal(bare.find("[data-test=director-who] .topbar__name")!.textContent, "alice");
  assert.equal(bare.find("[data-test=director-who] .persona__initial")!.textContent, "A");
  const faced = await mount(Header, props({ director: { name: "bob", face: "/api/director/avatar" } }));
  assert.equal(faced.find("[data-test=director-who] img")!.getAttribute("src"), "/api/director/avatar");
  assert.equal((await mount(Header, props())).find("[data-test=director-who]"), null);
});
