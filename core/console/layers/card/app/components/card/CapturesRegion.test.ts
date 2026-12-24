import { computed, defineComponent, h, ref, Suspense } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { provideKeyboard } from "../../../../../app/composables/useKeymap.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { CAPTURES, detail } from "../../../test/fixtures.ts";
import Region from "./CapturesRegion.vue";

const CapturesRegion = defineComponent({ props: ["card", "shelf"], render() { return h(Suspense, null, { default: () => h(Region, { card: this.card, shelf: this.shelf }) }); } });

startEach(import.meta.url);

const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));
const serve = () => gateway.on("GET /api/cards/16", detail({ card: { ...detail().card, id: 16 } }));
const pressed = (find: (s: string) => Element | null) => find("[data-test=card-zone]")!.getAttribute("aria-pressed");
const click = (el: Element | null) => (el as HTMLButtonElement).click();
const large = async (find: (s: string) => Element | null) => { click(find("[data-test=capture-tile]")); await settle(); };

test("542:C1 the region gives card.viewer.zone: a first call turns the mode on, a second off, and unmounted it is gone", async () => {
  serve();
  const { find, unmount } = await mount(CapturesRegion, { card: "16", shelf: CAPTURES });
  await settle();
  assert.equal(find("[data-test=card-zone]"), null, "649: no Zone on the sheet");
  assert.equal(acts()["card.viewer.zone"], undefined);
  await large(find);
  assert.equal(typeof acts()["card.viewer.zone"], "function");
  assert.equal(pressed(find), "false");
  acts()["card.viewer.zone"]!();
  await settle();
  assert.equal(pressed(find), "true");
  assert.ok(find("[data-test=card-zone-hint]"));
  acts()["card.viewer.zone"]!();
  await settle();
  assert.equal(pressed(find), "false");
  assert.equal(find("[data-test=card-zone-hint]"), null);
  unmount();
  assert.equal(acts()["card.viewer.zone"], undefined);
});

test("542:C4 while Zone is unusable (swept) the region has no act, and the mode is still off back on side by side", async () => {
  serve();
  const { find, findAll, unmount } = await mount(CapturesRegion, { card: "16", shelf: CAPTURES });
  await settle();
  await large(find);
  const sweep = findAll("button").find((b) => /Balayage/i.test(b.textContent ?? ""));
  assert.ok(sweep, "the sweep mode button");
  click(sweep!);
  await settle();
  assert.equal(acts()["card.viewer.zone"], undefined);
  const side = findAll("button").find((b) => /côte à côte/i.test(b.textContent ?? ""));
  click(side!);
  await settle();
  assert.equal(pressed(find), "false");
  unmount();
});

test("changing the card puts the mode off", async () => {
  serve();
  gateway.on("GET /api/cards/17", detail({ card: { ...detail().card, id: 17 } }));
  const { find, set, unmount } = await mount(CapturesRegion, { card: "16", shelf: CAPTURES });
  await settle();
  await large(find);
  acts()["card.viewer.zone"]!();
  await settle();
  assert.equal(pressed(find), "true");
  await set({ card: "17" });
  await settle();
  assert.equal(pressed(find), "false");
  unmount();
});

test("the keys of the Zone mode follow the console's keyboard as it changes, the keyboard being the layout's and not the harness's empty one", async () => {
  serve();
  const bound = ref<{ id: string; keys: string[] }[]>([]);
  const Layout = defineComponent({ setup() { provideKeyboard({ bound: computed(() => bound.value) as never, catalogue: computed(() => []) }); return () => h(CapturesRegion, { card: "16", shelf: CAPTURES }); } });
  const { find, unmount } = await mount(Layout);
  await settle();
  await large(find);
  assert.equal(find("[data-test=card-zone] kbd"), null);
  bound.value = [{ id: "card.viewer.zone", keys: ["z"] }];   // the layout binds the page's commands once it is mounted: the region's keys are read again, in the scheduler, where no instance is current
  await settle();
  assert.equal(find("[data-test=card-zone] kbd")?.textContent, "Z");
  unmount();
});

test("changing the shelf's type puts the mode off", async () => {
  serve();
  const { find, set, unmount } = await mount(CapturesRegion, { card: "16", shelf: CAPTURES });
  await settle();
  await large(find);
  acts()["card.viewer.zone"]!();
  await settle();
  assert.equal(pressed(find), "true");
  await set({ shelf: { ...CAPTURES, type: "other" } });
  await settle();
  assert.equal(pressed(find), "false");
  unmount();
});
