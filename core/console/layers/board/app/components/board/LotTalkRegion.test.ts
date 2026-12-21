// The region of a lot's conversation (card 598, T3) on the fake gateway: the Director writes to the lot's steward and reads the answer without leaving the page. Three states, all read: a post declared, no post, a lot landed.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotTalkRegion from "./LotTalkRegion.vue";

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
const shown = async (read: () => unknown) => { serve(read); const m = await mount(LotTalkRegion, { board: "flux", lot: "1.9.0" }); await settle(); return m; };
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
  const { find } = await shown(() => talk({ landed: true }));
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
