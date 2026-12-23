import { test } from "node:test";
import assert from "node:assert/strict";
import { mount as mountPane } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import TalkPane from "./TalkPane.vue";

startEach(import.meta.url);

const session = { id: "s1", name: "talk-air" };
const talk = (name: string) => ({ name, archived: false, outcome: "", title: `Titre ${name}`, current: null, cost_usd: 0.5, working: false, due: false });
const persona = { id: "air", name: "Air", has_face: false };
const base = { title: "Conversation · Air", conversations: [talk("talk-air.2"), talk("talk-air")], selected: "talk-air.2", fresh: false, persona, agentTo: "/agents/air", session };
const mount = async (props: Record<string, unknown> = base) => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "talk-air", status: "done", owner: "director" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/annotate", { id: "s1" });
  const m = await mountPane(TalkPane, props);
  await settle();
  return m;
};

test("the pane draws the head, the conversations' bar and the conversation, with no drawer around them", async () => {
  const { find } = await mount();
  assert.equal(find("[data-slideover]"), null);
  assert.ok(find("[data-test=talk-page]"));
  assert.ok(find("[data-test=talks]"));
  assert.ok(find("[data-test=chat]"));
  assert.ok(find("textarea[data-test=talk]"));
});

test("it says what the Director does: pick, begin and dismiss from the head; a rename is the region's, and the owner is told", async () => {
  const { find, findAll, emitted } = await mount();
  const buttons = findAll("[data-test=talk-pick] button") as HTMLElement[];
  buttons[1]!.click();
  assert.deepEqual(emitted.pick, [["talk-air"]]);
  buttons[2]!.click();
  assert.deepEqual(emitted.begin, [[]]);
  (find("[data-test=title-text]") as HTMLElement).click();
  await settle();
  const input = find("[data-test=title-input]") as HTMLInputElement;
  input.value = "Mon titre";
  input.dispatchEvent(new Event("input"));
  find(".sess-title__form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(emitted.retitled, [[]]);
  (find("[data-test=talk-head-close]") as HTMLElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});

test("files are offered unless the owner's route takes none", async () => {
  const offered = await mount();
  assert.ok(offered.find("[data-test=attach]"));
  offered.unmount();
  const none = await mount({ ...base, files: false });
  assert.equal(none.find("[data-test=attach]"), null);
});

test("a panel that has something to say of the one spoken to (its rights) says it in one line above the conversations, and none otherwise", async () => {
  const said = await mount({ ...base, context: "Voit le dépôt · lecture seule déclarée" });
  assert.equal(said.find("[data-test=talk-context]")!.textContent, "Voit le dépôt · lecture seule déclarée");
  said.unmount();
  const none = await mount({ ...base });
  assert.equal(none.find("[data-test=talk-context]"), null);
});
