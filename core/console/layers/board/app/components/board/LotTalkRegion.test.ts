// The region of a lot's conversation (card 598, T3) on the fake gateway: the Director writes to the lot's steward and reads the answer without leaving the page. Three states, all read: a post declared, no post, a lot landed.
import { test } from "node:test";
import { defineComponent, h } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotTalkRegion from "./LotTalkRegion.vue";
import LotRegion from "./LotRegion.vue";

startEach(import.meta.url);

const talk = (more = {}) => ({ conversations: [{ name: "talk-flux-satie", archived: false, title: "", current: { id: "s1", name: "satie" } }], steward: "satie", steward_name: "Satie", landed: false, ...more });
const serve = (read: () => unknown, lots = [{ name: "1.9.0", goal: "", state: "open", cards: 0 }]) => {
  gateway.on("GET /api/boards/flux/lots/1.9.0/conversations", read);
  gateway.on("POST /api/boards/flux/lots/1.9.0/conversations", { ok: true });
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", () => ({ board: "flux", lots }));
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "satie", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
};
const shown = async (read: () => unknown, lots?: { name: string; goal: string; state: string; cards: number }[]) => { serve(read, lots); const m = await mount(LotTalkRegion, { board: "flux", lot: "1.9.0" }); await settle(); return m; };
const write = async (find: (s: string) => Element | null, text: string) => {
  const area = find("[data-test=lot-talk-composer]") as HTMLTextAreaElement;
  area.value = text;
  area.dispatchEvent(new Event("input"));
  await settle();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
};

test("598:C10 a message is posted to the lot's conversations, then the conversation is read again", async () => {
  const { find } = await shown(() => talk());
  assert.equal(gateway.to("GET /api/boards/flux/lots/1.9.0/conversations").length, 1);
  await write(find, "Qu'est-ce qui bloque ?");
  assert.deepEqual(gateway.to("POST /api/boards/flux/lots/1.9.0/conversations").map((c) => (c.body as { text: string }).text), ["Qu'est-ce qui bloque ?"]);
  assert.equal(gateway.to("GET /api/boards/flux/lots/1.9.0/conversations").length, 2);
});

test("598:C10 a lot whose name has a space and an accent is aimed at by its encoded name", async () => {
  gateway.on("GET /api/boards/flux/lots/Lot%20%C3%A9t%C3%A9/conversations", talk());
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots: [] }, clones: [] }));
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "satie", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  await mount(LotTalkRegion, { board: "flux", lot: "Lot été" });
  await settle();
  assert.equal(gateway.to("GET /api/boards/flux/lots/Lot%20%C3%A9t%C3%A9/conversations").length, 1);
});

test("598:C5 with no post declared there is the notice of `[lots] steward`, a link to the configuration, and no field", async () => {
  const { find } = await shown(() => talk({ conversations: [], steward: "", steward_name: "" }));
  assert.match(find("[data-test=lot-talk-nopost]")!.textContent!, /\[lots\]/);
  assert.equal(find("[data-test=lot-talk-nopost] a")!.getAttribute("href"), "/instance/boards/flux");
  assert.equal(find("[data-test=lot-talk-composer]"), null);
});

test("598:C11 a landed lot's conversation is read, with no field and a Reopen that sends {landed: false}", async () => {
  const { find } = await shown(() => talk(), [{ name: "1.9.0", goal: "", state: "landed", cards: 0 }]);
  assert.equal(find("[data-test=lot-talk-composer]"), null);
  assert.match(find("[data-test=lot-talk-landed]")!.textContent!, /Lot atterri/);
  (find("[data-test=lot-talk-reopen]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", landed: false }]);
});

test("598:C6 a post declared and no message yet: the empty start, with its field", async () => {
  const { find } = await shown(() => talk({ conversations: [] }));
  assert.ok(find("[data-test=lot-talk-composer]"));
});

test("598:R2 the head's gestures land and reopen the lot, and the conversation beside it follows at once: one source for `landed`", async () => {
  let lots = [{ name: "1.9.0", goal: "", state: "open", cards: 0 }];
  gateway.on("GET /api/boards/flux/lots/1.9.0/conversations", () => talk());  // the conversation's own read never says the lot landed
  gateway.on("POST /api/boards/flux/lots/1.9.0/conversations", { ok: true });
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots }, clones: [] }));
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { landed: boolean } }) => { lots = [{ ...lots[0]!, state: body.landed ? "landed" : "open" }]; return { board: "flux", lots }; });
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "satie", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const both = defineComponent({ render: () => h("div", [h(LotRegion, { board: "flux", lot: "1.9.0" }), h(LotTalkRegion, { board: "flux", lot: "1.9.0" })]) });
  const { find } = await mount(both);
  await settle();
  assert.ok(find("[data-test=lot-talk-composer]"));
  (find("[data-test=lot-land]") as HTMLButtonElement).click();
  await settle();
  (find("[data-test=lot-land-confirm]") as HTMLButtonElement).click();
  await settle();
  assert.equal(find("[data-test=lot-talk-composer]"), null);
  assert.ok(find("[data-test=lot-talk-landed]"));
  (find("[data-test=lot-reopen]") as HTMLButtonElement).click();
  await settle();
  assert.equal(find("[data-test=lot-talk-landed]"), null);
  assert.ok(find("[data-test=lot-talk-composer]"));
});

test("598:R5 a lot the board does not know is a notice in the conversation, not a reading that never ends", async () => {
  gateway.on("GET /api/boards/flux/lots/9.9.9/conversations", () => { throw gateway.failure(404, "pas de lot", "LOT"); });
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots: [] }, clones: [] }));
  const { find } = await mount(LotTalkRegion, { board: "flux", lot: "9.9.9" });
  await settle();
  assert.equal(find("[data-test=lot-talk] [class*=empty]"), null);
  assert.ok(find("[data-test=lot-talk-unknown]"));
  assert.equal(find("[data-test=lot-talk-composer]"), null);
});

test("637:C5 an unsent first message stays with its lot, and shows in no other", async () => {
  for (const name of ["a", "b"]) gateway.on(`GET /api/boards/flux/lots/${name}/conversations`, talk({ conversations: [] }));
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots: ["a", "b"].map((name) => ({ name, goal: "", state: "open", cards: 0 })) }, clones: [] }));
  const open = async (lot: string) => {
    const m = await mount(LotTalkRegion, { board: "flux", lot });
    await settle();
    return { ...m, area: m.find("[data-test=lot-talk-composer]") as HTMLTextAreaElement };
  };
  const first = await open("a");
  first.area.value = "Où en es-tu ?";
  first.area.dispatchEvent(new Event("input"));
  await settle();
  first.unmount();
  const other = await open("b");
  assert.equal(other.area.value, "");
  other.unmount();
  assert.equal((await open("a")).area.value, "Où en es-tu ?");
});
