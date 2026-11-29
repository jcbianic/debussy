import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { ADVICE, WAITING } from "../../../test/fixtures.ts";
import { cardTalkAsks } from "../../utils/cardTalk.ts";
import TalkAsk from "./TalkAsk.vue";

const NOW = Date.parse("2026-11-09T10:17:00Z");
const [pending, session] = cardTalkAsks({ waiting: [WAITING, ADVICE], journal: [] }, null);
const done = cardTalkAsks({
  waiting: [],
  journal: [
    { id: 14, at: "2026-11-09T10:05:00Z", actor: "id-1", actor_name: "card-42", kind: "question", label: "Question au Directeur", text: "Une page ou deux ?", card: 1, card_title: "" },
    { id: 17, at: "2026-11-09T10:09:00Z", actor: "director", actor_name: "Directeur", kind: "answer", label: "Réponse du Directeur", text: "Une seule.", to: 14, card: 1, card_title: "" },
  ],
}, null)[0]!;
const props = (more = {}) => ({ ask: pending!, target: false, now: NOW, ...more });

test("an ask that waits is a bubble of its author with the human accent: what it says, and since when it waits", async () => {
  const { find } = await mount(TalkAsk, props());
  const ask = find("[data-test=card-ask-14]")!;
  assert.equal(ask.getAttribute("data-state"), "pending");
  assert.match(ask.textContent!, /card-42/);
  assert.match(find("[data-test=card-ask-state]")!.textContent!, /Attend ta réponse\s*·\s*depuis 12 min/);
  assert.match(find(".card-talk-ask__text")!.textContent!, /Une page ou deux \?\s*Le tri change selon le choix\./);
  assert.ok(find(".card-talk-ask__text strong"), "what an agent writes is drawn as markdown");
});

test("an ask that waits and is not the target offers « Répondre à celle-ci »; the target does not, and says so", async () => {
  const { find, emitted, set } = await mount(TalkAsk, props());
  (find("[data-test=card-ask-pick]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.pick, [[14]]);
  await set({ target: true });
  assert.equal(find("[data-test=card-ask-pick]"), null);
  assert.notEqual(find("[data-test=card-ask-14]")!.getAttribute("data-target"), null);
});

test("an ask answered is quiet and shows the answer under it, with who answered", async () => {
  const { find } = await mount(TalkAsk, props({ ask: done }));
  assert.equal(find("[data-test=card-ask-14]")!.getAttribute("data-state"), "done");
  assert.match(find("[data-test=card-ask-state]")!.textContent!, /Répondue/);
  assert.match(find("[data-test=card-ask-answer]")!.textContent!, /Réponse du Directeur\s*Une seule\./);
  assert.equal(find("[data-test=card-ask-pick]"), null);
  assert.doesNotMatch(find("[data-test=card-ask-14]")!.textContent!, /depuis/);
});

test("a line a session answers says who answers and has no button", async () => {
  const { find } = await mount(TalkAsk, props({ ask: session! }));
  assert.match(find("[data-test=card-ask-other]")!.textContent!, /Une session répond/);
  assert.equal(find("[data-test=card-ask-pick]"), null);
});
