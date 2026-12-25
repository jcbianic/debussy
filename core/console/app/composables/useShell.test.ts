import { test } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, h, ref } from "vue";
import { renderToString } from "vue/server-renderer";
import { useDrawnWidth, useWindowWidth, useRailIcons, asideFocus, asideShow, type useAside, useAsideClaim, useAsideDrawer, sidebarFolded, sidebarToggle, useSidebar, useSidebarClaim, useCrumbName, useCrumbNames, useCrumbs, useCrumbTrail } from "./useShell.ts";
import type { RailSection } from "../utils/rail.ts";
import { nuxt } from "../../test/nuxt.ts";
import { mountComposable, startEach, tick, settle } from "../../test/composable.ts";

startEach(import.meta.url);

const sidebar = (collapsed: boolean, squeezed: boolean) => ({ collapsed: ref(collapsed), squeezed: ref(squeezed) });

test("the sidebar is drawn folded by the Director's choice, or for the page's room", () => {
  assert.equal(sidebarFolded(sidebar(false, false)), false);
  assert.equal(sidebarFolded(sidebar(true, false)), true);
  assert.equal(sidebarFolded(sidebar(false, true)), true);
});

test("the button unfolds a sidebar folded for room without remembering anything: the choice stays unfolded", () => {
  const s = sidebar(false, true);
  sidebarToggle(s);
  assert.equal(sidebarFolded(s), false);
  assert.equal(s.collapsed.value, false);
  assert.equal(s.squeezed.value, false);
});

test("the button unfolds a sidebar the Director folded, and folds an open one: that is remembered", () => {
  const s = sidebar(true, false);
  sidebarToggle(s);
  assert.deepEqual([s.collapsed.value, s.squeezed.value], [false, false]);
  sidebarToggle(s);
  assert.deepEqual([s.collapsed.value, s.squeezed.value], [true, false]);
});

test("a page that asks for the room has the sidebar folded from the layout's own render, before the page's setup ran, whatever the width", async () => {
  const { result, unmount } = await mountComposable(() => useSidebar(() => true));
  assert.equal(result.folded.value, true, "folded as the server draws it: the route says it, no page's setup is waited for");
  assert.equal(result.collapsed.value, false, "the Director's choice is not touched");
  await unmount();
});

test("459 asideFocus toggles the fold for focus and never writes the fold the shell remembers", () => {
  for (const folded of [true, false]) {
    const aside = { folded: ref(folded), squeezed: ref(false) } as unknown as ReturnType<typeof useAside>;
    asideFocus(aside);
    assert.equal(aside.squeezed.value, true);
    assert.equal(aside.folded.value, folded);
    asideFocus(aside);
    assert.equal(aside.squeezed.value, false);
    assert.equal(aside.folded.value, folded);
  }
});

test("459 asideShow is a request the rail answers: it names the section, and asking twice is a new request", () => {
  const aside = { show: ref(null) } as unknown as ReturnType<typeof useAside>;
  asideShow(aside, "card-rail-feedback");
  const first = aside.show.value;
  assert.equal(first?.name, "card-rail-feedback");
  asideShow(aside, "card-rail-feedback");
  assert.notEqual(aside.show.value, first, "the same name again still changes the value, so that a watcher sees it");
});

test("539 a conditional claim takes the fold when it turns true, and takes it afresh after it turned false", async () => {
  const folded = () => nuxt.states.get("sidebar-squeezed")?.value ?? false;
  const on = ref(false);
  const { unmount } = await mountComposable(() => useSidebarClaim(() => on.value));
  assert.equal(folded(), false, "a claim that is not on folds nothing");
  on.value = true; await settle();
  assert.equal(folded(), true);
  nuxt.states.get("sidebar-squeezed")!.value = false;
  await settle();
  assert.equal(folded(), false, "the Director's unfold stands while the claim keeps its value");
  on.value = true; await settle();
  assert.equal(folded(), false);
  on.value = false; await settle();
  assert.equal(folded(), false);
  on.value = true; await settle();
  assert.equal(folded(), true, "taken afresh, folded again");
  on.value = false; on.value = true; await settle();
  assert.equal(folded(), true, "off then on within a tick keeps the fold");
  await unmount();
});

test("561:C1, 561:C4 a claim that turns false, or whose page leaves, leaves the sidebar folded", async () => {
  const state = () => nuxt.states.get("sidebar-squeezed")!;
  const on = ref(true);
  const { unmount } = await mountComposable(() => useSidebarClaim(() => on.value));
  await settle();
  assert.equal(state().value, true);
  on.value = false; await settle();
  assert.equal(state().value, true, "the claim turned false: the sidebar stays folded");
  await unmount(); await settle();
  assert.equal(state().value, true, "the page left: the sidebar stays folded");
  state().value = false;
  const again = await mountComposable(() => useSidebarClaim(() => true));
  await settle();
  assert.equal(state().value, true, "the claim was given back: a page that arrives afresh folds again");
  await again.unmount();
});

test("532 the window's width is written at the mount, once a burst of resizes has settled, and no longer once the layout is gone", async () => {
  const was = window.innerWidth;
  const set = (w: number) => { Object.defineProperty(window, "innerWidth", { configurable: true, value: w }); window.dispatchEvent(new Event("resize")); };
  try {
    set(1200);
    nuxt.states.set("cookie:debussy-width", ref(390));   // another window's
    let drawn: number | null = null;
    const { result, unmount } = await mountComposable(() => { useWindowWidth(); const width = useDrawnWidth(); drawn = width.value; return { width }; });
    const written = () => nuxt.states.get("cookie:debussy-width")?.value;
    assert.deepEqual([drawn, result.width.value], [390, 1200], "drawn on what the browser last said, then on its own");
    assert.equal(written(), 1200);
    set(1300); set(1440);
    assert.equal(written(), 1200, "a resize in motion writes nothing yet");
    await tick(250);
    assert.deepEqual([written(), result.width.value], [1440, 1440], "the width it came to rest at");
    set(1500);
    await unmount();
    await tick(250);
    assert.equal(written(), 1440, "the layout is gone: nothing is written");
  } finally { Object.defineProperty(window, "innerWidth", { configurable: true, value: was }); }
});

test("a page that hydrates keeps its rail as the server drew it, then takes the cookies of now: one the browser kept was drawn before the rail was folded, or the window's width known", async (t) => {
  Object.assign(globalThis, { defineShortcuts: () => {} });   // Nuxt UI's: Escape closes the panel, the e2e's
  t.after(() => { Reflect.deleteProperty(globalThis, "defineShortcuts"); });
  for (const hydrating of [false, true]) {
    nuxt.states.clear();
    nuxt.hydrating = hydrating;
    for (const [cookie, said] of [["debussy-aside-folded", true], ["debussy-width", 1200]] as const) nuxt.states.set(`cookie:${cookie}`, ref(said));
    let atSetup: boolean[] = [];
    const { result, unmount } = await mountComposable(() => {
      const aside = useAsideDrawer();
      useAsideClaim(1156);
      atSetup = [aside.folded.value, aside.squeezed.value];
      return aside;
    });
    assert.deepEqual(atSetup, hydrating ? [false, false] : [true, true]);
    assert.equal(result.folded.value, true, "once mounted");
    assert.equal(nuxt.states.get("cookie:debussy-aside-folded")!.value, true, "and what is remembered is left as it was");
    await unmount();
  }
});

test("the server draws the icons of a folded rail once its regions have said their sections, and the page hydrates onto those, whichever it has set up itself by then", async () => {
  const section = (name: string, more: Partial<RailSection> = {}): RailSection => ({ name, title: name.toUpperCase(), icon: `i-${name}`, open: ref(true), el: ref(null), ...more });
  const sections = [section("ceilings", { alert: { count: 2, label: "2 à voir" } })];
  const html = renderToString(createSSRApp({ setup() {
    const icons = useRailIcons(() => sections, true);
    setTimeout(() => { sections.push(section("runners")); }, 0);   // a region's, its reads there
    return () => h("nav", icons.value.map((s) => [s.title, s.alert?.count].join(" ")).join());
  } }));
  await settle();
  await tick(1);
  assert.equal(await html, "<nav>CEILINGS 2,RUNNERS </nav>");
  for (const [hydrating, drawn, atSetup] of [[true, true, ["ceilings", "runners"]], [false, true, ["ceilings"]], [true, false, ["ceilings"]]] as const) {   // the last: a cold start's page, which no server drew
    Object.assign(nuxt, { hydrating, drawn });
    let first: string[] = [];
    const { result, unmount } = await mountComposable(() => { const icons = useRailIcons(() => sections.slice(0, 1), false); first = icons.value.map((s) => s.name); return icons; });
    assert.deepEqual([first, result.value.map((s) => s.name)], [atSetup, ["ceilings"]]);
    await unmount();
  }
});

test("a page names its crumb and its trail at once at a navigation, and only once mounted when it hydrates: the header hydrates onto what the server drew", async () => {
  for (const hydrating of [false, true]) {
    nuxt.states.clear();
    nuxt.hydrating = hydrating;
    const name = ref("Flux");
    let atSetup: unknown[] = [];
    const { unmount } = await mountComposable(() => {
      useCrumbName("tm00bd", name);
      useCrumbs(() => [{ label: name.value }]);
      atSetup = [useCrumbNames().value.tm00bd, useCrumbTrail().value?.crumbs[0]!.label];
    });
    assert.deepEqual(atSetup, hydrating ? [undefined, undefined] : ["Flux", "Flux"]);
    await tick(0);
    assert.deepEqual([useCrumbNames().value.tm00bd, useCrumbTrail().value?.crumbs[0]!.label], ["Flux", "Flux"]);
    name.value = "Flot";
    await settle();
    assert.equal(useCrumbNames().value.tm00bd, "Flot", "and it follows the name");
    await unmount();
    name.value = "Rien";
    await settle();
    assert.equal(useCrumbNames().value.tm00bd, "Flot", "until the page leaves");
  }
});
