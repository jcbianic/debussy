import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Header from "./Header.vue";

const props = (o: Record<string, unknown> = {}) => ({ crumbs: [{ label: "Sessions" }], narrow: false, open: false, aside: false, asideOpen: false, ...o });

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

test("in English, the labels the screen reader hears are in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Header, props({ narrow: true, aside: true }));
    assert.equal(find("#nav-menu")!.getAttribute("aria-label"), "Open the navigation");
    assert.equal(find("nav.crumbs")!.getAttribute("aria-label"), "Breadcrumbs");
    assert.equal(find("[data-test=palette-open]")!.getAttribute("title"), "Commands and keyboard shortcuts");
    assert.equal(find("[data-test=aside-open]")!.getAttribute("aria-label"), "Open the panel");
  });
});
