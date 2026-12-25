// The region of a lot's conversation (card 598, T3) on the fake gateway: the Director writes to the lot's steward and reads the answer without leaving the page. Three states, all read: a post declared, no post, a lot landed.
import { test } from "node:test";
import { defineComponent, h } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotTalkRegion from "./LotTalkRegion.vue";
import LotRegion from "./LotRegion.vue";

startEach(import.meta.url);

const conv = (key: string, name: string, session: string, more = {}) => ({ key, name, archived: false, working: false, outcome: "", title: name, cost_usd: 0.2, current: { id: session, name: "satie", title: "", awaits: false, status: "done", pending: 0 }, ...more });
const talk = (more = {}) => ({ conversations: [conv("assignment:1", "talk-flux-satie", "s1")], steward: "satie", steward_name: "Satie", ...more });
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

test("664:C1 with a meaning and no steward, the sample is the line alone: a second `[lots]` would break the file", async () => {
  serve(() => talk({ conversations: [], steward: "", steward_name: "" }));
  gateway.on("GET /api/boards/flux", () => ({ board: { id: "flux", name: "Flux", lots: [], lots_meaning: "Une version." }, clones: [] }));
  const { find } = await mount(LotTalkRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(find("[data-test=lot-talk-nopost] pre")!.textContent, 'steward = "satie"');
});

test("598:C11 a landed lot's conversation is read, with no field and a Reopen that sends {state: 'open'}", async () => {
  const { find } = await shown(() => talk(), [{ name: "1.9.0", goal: "", state: "landed", cards: 0 }]);
  assert.equal(find("[data-test=lot-talk-composer]"), null);
  assert.match(find("[data-test=lot-talk-landed]")!.textContent!, /Lot atterri/);
  (find("[data-test=lot-talk-reopen]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", state: "open" }]);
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
  gateway.on("PUT /api/boards/flux/lots", ({ body }: { body: { state: "open" | "landed" } }) => { lots = [{ ...lots[0]!, state: body.state }]; return { board: "flux", lots }; });
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "satie", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const both = defineComponent({ render: () => h("div", [h(LotRegion, { clock: () => 0, board: "flux", lot: "1.9.0" }), h(LotTalkRegion, { board: "flux", lot: "1.9.0" })]) });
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

test("665:C2 a refusal of the conversations' read for a lot the board still has is no « unknown »: the lot is taking another name", async () => {
  const { find } = await shown(() => { throw gateway.failure(404, "pas de lot", "LOT"); });
  assert.equal(find("[data-test=lot-talk-unknown]"), null);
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

const session = (id: string, said: string) => {
  gateway.on(`GET /api/sessions/${id}`, { session: { id, name: "satie", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on(`GET /api/sessions/${id}/trace`, { runs: [] });
  return said;
};
const rows = (findAll: (s: string) => Element[]) => findAll("[data-test=board-talk-row]");
const titles = (findAll: (s: string) => Element[]) => rows(findAll).map((r) => r.querySelector(".board-talks__title")!.textContent);
const marked = (findAll: (s: string) => Element[]) => rows(findAll).filter((r) => r.getAttribute("aria-current")).map((r) => r.querySelector(".board-talks__title")!.textContent);
const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };
const sent = () => gateway.to("POST /api/boards/flux/lots/1.9.0/conversations").map((c) => c.body);

test("635:C1 « Nouvelle » then a message opens a second conversation, which is the one chosen; the first stays in the list", async () => {
  let conversations = [conv("assignment:1", "lot-a", "s1")];
  const { find, findAll } = await shown(() => talk({ conversations }));
  gateway.on("POST /api/boards/flux/lots/1.9.0/conversations", () => { conversations = [conv("assignment:2", "lot-b", "s2"), ...conversations]; return { ok: true }; });
  session("s2", "");
  await click(find("[data-test=board-talk-new]"));
  assert.deepEqual(marked(findAll), []);
  assert.match(find("[data-test=lot-talk]")!.textContent!, /Nouvelle conversation : le premier message la fait naître/);
  assert.equal(document.activeElement, find("[data-test=lot-talk-composer]"));
  await write(find, "Autre sujet");
  assert.deepEqual(sent(), [{ text: "Autre sujet", new: true }]);
  assert.deepEqual(titles(findAll), ["lot-b", "lot-a"]);
  assert.deepEqual(marked(findAll), ["lot-b"]);
});

test("635:C1 a picked conversation is the one written to, by its name", async () => {
  session("s2", "");
  const { find, findAll } = await shown(() => talk({ conversations: [conv("assignment:2", "lot-b", "s2"), conv("assignment:1", "lot-a", "s1")] }));
  await click(rows(findAll)[1]!.querySelector("[data-test=board-talk-pick]"));
  await write(find, "Ici");
  assert.deepEqual(sent(), [{ text: "Ici", conversation: "lot-a" }]);
});

test("635:C3 the conversation from before is in the list, chosen, and its session is the one read", async () => {
  const { findAll } = await shown(() => talk());
  assert.deepEqual([titles(findAll), marked(findAll)], [["talk-flux-satie"], ["talk-flux-satie"]]);
  assert.ok(gateway.to("GET /api/sessions/s1").length > 0);
});

test("635:C3 with no conversation there is no list", async () => {
  const { find } = await shown(() => talk({ conversations: [] }));
  assert.equal(find("[data-test=board-talks]"), null);
});

test("635:C4 closing the one read takes its row away and shows the next; « Archivées » brings it back, read only, even with its name used again", async () => {
  let conversations = [conv("assignment:2", "lot-b", "s2", { title: "Deux" }), conv("assignment:1", "lot-a", "s1", { title: "Une" })];
  session("s2", "");
  const { find, findAll } = await shown(() => talk({ conversations }));
  gateway.on("POST /api/assignments/assignment%3A2/close", () => { conversations = [{ ...conversations[0]!, archived: true, outcome: "done" }, conversations[1]!]; return { ok: true }; });
  await click(rows(findAll)[0]!.querySelector("[data-test=board-talk-done]"));
  assert.deepEqual(gateway.to("POST /api/assignments/assignment%3A2/close").map((c) => c.body), [{ outcome: "done" }]);
  assert.deepEqual([titles(findAll), marked(findAll)], [["Une"], ["Une"]]);
  conversations = [conv("assignment:3", "lot-b", "s3", { title: "Trois" }), ...conversations];
  session("s3", "");
  const box = find("[data-test=board-talk-archived]") as HTMLInputElement;
  box.checked = true;
  box.dispatchEvent(new Event("change"));
  await settle();
  await click(rows(findAll).find((r) => r.textContent!.includes("Deux"))!.querySelector("[data-test=board-talk-pick]"));
  assert.deepEqual(marked(findAll), ["Deux"]);
  assert.match(find("[data-test=lot-talk-closed]")!.textContent!, /Conversation close, en lecture/);
  assert.equal(find("[data-test=lot-talk-composer]"), null);
  box.checked = false;
  box.dispatchEvent(new Event("change"));
  await settle();
  assert.equal(find("[data-test=lot-talk-closed]"), null);
  assert.ok(find("[data-test=lot-talk-composer]"));
});

test("635:C4 a refused closing is said, and the row stays", async () => {
  const { find, findAll } = await shown(() => talk());
  gateway.on("POST /api/assignments/assignment%3A1/close", () => { throw gateway.failure(409, "elle travaille", "WORKING"); });
  await click(rows(findAll)[0]!.querySelector("[data-test=board-talk-dropped]"));
  assert.match(find("[data-test=lot-talk-error]")!.textContent!, /elle travaille/);
  assert.equal(rows(findAll).length, 1);
});

test("635:C5 a landed lot: the list is read, with neither « Nouvelle » nor closing, and Reopen stands where the field was", async () => {
  session("s2", "");
  const conversations = [conv("assignment:2", "lot-b", "s2"), conv("assignment:1", "lot-a", "s1")];
  const { find, findAll } = await shown(() => talk({ conversations }), [{ name: "1.9.0", goal: "", state: "landed", cards: 0 }]);
  assert.equal(rows(findAll).length, 2);
  assert.equal(find("[data-test=board-talk-new]"), null);
  assert.equal(find("[data-test=board-talk-done]"), null);
  await click(rows(findAll)[1]!.querySelector("[data-test=board-talk-pick]"));
  assert.ok(find("[data-test=lot-talk-reopen]"));
  assert.equal(find("[data-test=lot-talk-composer]"), null);
});

test("647:C7 an abandoned lot's conversation is read, says « abandonné », never « atterri », and offers Reopen", async () => {
  const { find } = await shown(() => talk(), [{ name: "1.9.0", goal: "", state: "abandoned", cards: 0 }]);
  assert.equal(find("[data-test=lot-talk-composer]"), null);
  assert.match(find("[data-test=lot-talk-landed]")!.textContent!, /Lot abandonné : conversation en lecture\./);
  assert.doesNotMatch(find("[data-test=lot-talk]")!.textContent!, /atterri/);
  assert.ok(find("[data-test=lot-talk-reopen]"));
});
