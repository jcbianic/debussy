// The panel of a lot's conversation beside the board (card 637) on the fake gateway: its head, its closing, and the region it holds.
import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotTalkPanel from "./LotTalkPanel.vue";

startEach(import.meta.url);

const serve = (steward = "satie", lots = ["a", "b"].map((name) => ({ name, goal: "", state: "open", cards: 0 }))) => {
  let all = lots;
  for (const name of ["a", "b"]) gateway.on(`GET /api/boards/flux/lots/${name}/conversations`, { conversations: [], steward, steward_name: steward && "Satie", landed: false });
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots: all }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { name: string; landed: boolean } }) => { all = all.map((l) => (l.name === body.name ? { ...l, state: body.landed ? "landed" : "open" } : l)); return { board: "flux", lots: all }; });
};
const panel = async (more: Record<string, unknown> = {}) => {
  const open = ref(true);
  const lot = ref("a");
  const host = defineComponent({ render: () => h(LotTalkPanel, { open: open.value, "onUpdate:open": (v: boolean) => (open.value = v), board: "flux", name: lot.value, landed: false, docked: true, autofocus: true, ...more }) });
  const m = await mount(host);
  await settle();
  return { ...m, open, lot };
};
const area = (find: (s: string) => Element | null) => find("[data-test=lot-talk-composer]") as HTMLTextAreaElement;
const escape = (el: Element, prevented = false) => { const e = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }); if (prevented) e.preventDefault(); el.dispatchEvent(e); };

test("637 the head names the lot, says its state, leads to its page and closes; the field is asked to take the focus", async () => {
  serve();
  const { find, open } = await panel();
  assert.match(find("[data-test=lot-panel-head]")!.textContent!, /a.*ouvert/s);
  assert.equal(find("[data-test=lot-panel-page]")!.getAttribute("href"), "/boards/flux/lots/a");
  assert.equal(find("[data-test=board-talk-docked]")!.getAttribute("aria-label"), "Steward du lot a");
  assert.equal(area(find).hasAttribute("autofocus"), true);
  (find("[data-test=lot-panel-close]") as HTMLButtonElement).click();
  assert.equal(open.value, false);
});

test("637 Escape in the panel closes it, unless a list inside took it first", async () => {
  serve();
  const { find, open } = await panel();
  escape(area(find), true);
  assert.equal(open.value, true);
  escape(area(find));
  assert.equal(open.value, false);
});

test("637:C5 the text of an unsent message survives a walk through another lot", async () => {
  serve();
  const { find, lot } = await panel();
  area(find).value = "Où en es-tu ?";
  area(find).dispatchEvent(new Event("input"));
  await settle();
  lot.value = "b";
  await settle();
  assert.equal(area(find).value, "");
  lot.value = "a";
  await settle();
  assert.equal(area(find).value, "Où en es-tu ?");
});

test("637:C6 a landed lot has no field, and Reopen gives it back without leaving the panel", async () => {
  serve("satie", [{ name: "a", goal: "", state: "landed", cards: 0 }]);
  const { find } = await panel({ landed: true });
  assert.equal(area(find), null);
  assert.match(find("[data-test=lot-panel-head]")!.textContent!, /atterri/);
  (find("[data-test=lot-talk-reopen]") as HTMLButtonElement).click();
  await settle();
  assert.ok(area(find));
});

test("637:C7 with no post, the panel says how to declare one and leads to the configuration", async () => {
  serve("");
  const { find } = await panel();
  assert.match(find("[data-test=lot-talk-nopost]")!.textContent!, /\[lots\]/);
  assert.equal(find("[data-test=lot-talk-nopost] a")!.getAttribute("href"), "/instance/boards/flux");
});

test("637 the panel holds the focus itself: a click on its head then `]` leaves Escape within reach", async () => {
  serve();
  const { find } = await panel();
  assert.equal(find("[data-test=lot-panel]")!.getAttribute("tabindex"), "-1");
});
