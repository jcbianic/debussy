import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, ledOnceGone, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { useCard } from "./useCard.ts";
import { useCardDecide } from "./useCardDecide.ts";

startEach(import.meta.url);

/** The decision is the verdict region's; what the Director read is the card's, held by card: a decider of the same card, as the region's, sends what the page's acts moved on. */
const withDecider = (card: ReturnType<typeof useCard>) => ({ ...card, decide: useCardDecide(() => "1", () => card.data.value, card.refresh).decide });

test("what a prototype proposed is sent as an answer or a journal line; a refusal is said apart from the questionnaire's, and the next one goes", async () => {
  gateway.on("GET /api/cards/1", {});
  let answers = 0;
  gateway.on("POST /api/cards/1/answers", () => { if (++answers === 1) throw gateway.failure(422, "pas d'option « zzz »"); return {}; });
  gateway.on("POST /api/cards/1/journal", {});
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  assert.equal(await result.prototyped({ type: "choice", artifact: 12, question: "tri", option: "zzz" }), false);
  assert.match(result.prototyping.failure.value, /pas d'option/);
  assert.equal(result.answering.failure.value, "", "the questionnaire's own error is not touched");
  assert.equal(await result.prototyped({ type: "choice", artifact: 12, question: "tri", option: "a", note: "Plus clair" }), true);
  assert.equal(result.prototyping.failure.value, "");
  assert.deepEqual(gateway.to("POST /api/cards/1/answers").at(-1)!.body, { artifact: 12, question: "tri", option: "a", note: "Plus clair" });
  assert.equal(await result.prototyped({ type: "note", text: "Trop dense" }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/journal").at(-1)!.body, { kind: "prototype-answer", text: "Trop dense" });
  await settle();
  await unmount();
});

test("the answers of a questionnaire go in one send, a list, and the card is read again", async () => {
  gateway.on("GET /api/cards/1", {});
  gateway.on("POST /api/cards/1/answers", { count: 2 });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  const list = [{ artifact: 12, question: "mobile", option: "keep", note: "" }, { artifact: 12, question: "tri", option: "", note: "Autre chose" }];
  assert.equal(await result.answer(list), true);
  assert.equal(gateway.to("POST /api/cards/1/answers").length, 1);
  assert.deepEqual(gateway.to("POST /api/cards/1/answers")[0]!.body, list);
  assert.equal(await result.answer({ answers: list, closing: "Merci" }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/answers")[1]!.body, { answers: list, closing: "Merci" });
  await settle();
  await unmount();
});

test("a card is renamed through the gateway and read again; a refusal is its why and reads nothing again", async () => {
  gateway.on("GET /api/cards/1", {});
  let renames = 0;
  gateway.on("POST /api/cards/1/title", () => { if (++renames === 1) throw gateway.failure(422, "titre invalide : il ne peut pas être vide"); return {}; });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  await settle();
  const reads = gateway.to("GET /api/cards/1").length;
  assert.equal(await result.rename(""), false);
  assert.match(result.renaming.failure.value, /ne peut pas être vide/);
  assert.equal(result.failure.value, "", "the other acts' failure is not touched");
  assert.equal(gateway.to("GET /api/cards/1").length, reads, "a card that was not renamed is not read again");
  assert.equal(await result.rename("Un titre précis"), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/title").at(-1)!.body, { title: "Un titre précis" });
  assert.equal(result.renaming.failure.value, "");
  assert.equal(gateway.to("GET /api/cards/1").length, reads + 1);
  await settle();
  await unmount();
});

test("a conversation with an agent about the card goes through the gateway; a refusal is its why, and the agent is kept for the rail once it began", async () => {
  gateway.on("GET /api/cards/1", {});
  let sent = 0;
  gateway.on("POST /api/cards/1/agents/reviewer/conversations", () => { if (++sent === 1) throw gateway.failure(409, "l'agent ne se converse pas"); return { outcome: "started" }; });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  assert.equal(await result.talk({ agent: "reviewer", text: "Alors ?" }), false);
  assert.match(result.talking.failure.value, /ne se converse pas/);
  assert.equal(result.talked.value, "");
  assert.equal(await result.talk({ agent: "reviewer", text: "Alors ?" }), true);
  assert.equal(result.talked.value, "reviewer");
  assert.deepEqual(gateway.to("POST /api/cards/1/agents/reviewer/conversations").at(-1)!.body, { text: "Alors ?" });
  assert.equal(await result.talk({ agent: "reviewer", text: "", files: [new File([new Uint8Array([0x89, 0x50])], "photo.png")] }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/agents/reviewer/conversations").at(-1)!.body, { text: "", files: [{ name: "photo.png", data: "iVA=" }] });
  await settle();
  await unmount();
});

test("a line written from the rail takes its files with it, and its draft is empty again", async () => {
  gateway.on("POST /api/cards/1/journal", {});
  gateway.on("GET /api/cards/1", { writable: [{ id: "note" }] });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  await settle();
  result.line.value = { kind: "", text: "Voir.", files: [new File([new Uint8Array([0x89, 0x50])], "photo.png")] };
  assert.equal(await result.write(), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/journal").at(-1)!.body, { kind: "note", text: "Voir.", files: [{ name: "photo.png", data: "iVA=" }] });
  assert.deepEqual(result.line.value, { kind: "", text: "" });
  await unmount();
});

test("the files of a verdict, a reply, and a send go as uploads in base64, and none are sent when there are none", async () => {
  for (const route of ["decisions", "journal", "answers"]) gateway.on(`POST /api/cards/1/${route}`, {});
  gateway.on("GET /api/cards/1", { seen: 3 });
  const { result, unmount } = await mountComposable(() => withDecider(useCard(ref("1"))));
  await settle();
  result.catchUp();
  const photo = new File([new Uint8Array([0x89, 0x50])], "photo.png", { type: "image/png" });
  const upload = { name: "photo.png", data: "iVA=" };
  assert.equal(await result.decide({ decision: "validation", option: "ok", note: "Voir.", files: [photo] }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").at(-1)!.body, { decision: "validation", option: "ok", note: "Voir.", files: [upload], seen: 3 });
  result.message.value = "Voir."; result.files.value = [photo];
  assert.equal(await result.reply({ kind: "answer", to: 14 }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/journal").at(-1)!.body, { kind: "answer", to: 14, text: "Voir.", files: [upload] });
  const answers = [{ artifact: 12, question: "tri", option: "a", note: "" }];
  assert.equal(await result.answer({ answers, files: [photo] }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/answers").at(-1)!.body, { answers, files: [upload] });
  await settle();
  await unmount();
});

test("an act of the page that went through moves seen on, so that the decision that follows passes: the Director's own answer or demand is not a line he missed", async () => {
  let seen = 5;
  gateway.on("GET /api/cards/1", () => ({ seen, gate: seen, journal: [{ id: seen }] }));
  gateway.on("POST /api/cards/1/answers", () => { seen = 8; return {}; });
  gateway.on("POST /api/cards/1/demand", () => { seen = 11; return {}; });
  gateway.on("POST /api/cards/1/decisions", {});
  const { result, unmount } = await mountComposable(() => withDecider(useCard(ref("1"))));
  await settle();
  result.catchUp();
  seen = 7;
  await result.refresh();
  await result.decide({ decision: "d", option: "o", note: "" });
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 5);
  assert.equal(await result.answer({ artifact: 1, question: "q", option: "a", note: "" }), true);
  await result.decide({ decision: "d", option: "o", note: "" });
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 8);
  assert.equal(await result.demand({ required: ["x"] }), true);
  await result.decide({ decision: "d", option: "o", note: "" });
  assert.equal((gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { seen: number }).seen, 11);
  await settle();
  await unmount();
});

test("a reply writes the draft of the field as a line naming the line it answers, empties it when it went, and keeps it when it was refused", async () => {
  gateway.on("GET /api/cards/1", {});
  let sent = 0;
  gateway.on("POST /api/cards/1/journal", () => { if (++sent === 1) throw gateway.failure(422, "la ligne 14 a déjà sa réponse"); return {}; });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  await settle();
  result.message.value = "  Une seule. ";
  assert.equal(await result.reply({ kind: "answer", to: 14 }), false);
  assert.match(result.replying.failure.value, /déjà sa réponse/);
  assert.equal(result.message.value, "  Une seule. ", "the draft stays");
  assert.equal(await result.reply({ kind: "answer", to: 14 }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/journal").at(-1)!.body, { kind: "answer", to: 14, text: "Une seule." });
  assert.equal(result.message.value, "");
  assert.deepEqual(result.files.value, []);
  await settle();
  await unmount();
});

/** The gateway holds its answer to the send until `answer`, or refuses it with `refuse`. */
const hold = (route: string) => {
  let answer!: () => void, refuse!: () => void;
  const held = new Promise((yes, no) => { answer = () => yes({}); refuse = () => no(gateway.failure(409, "carte archivée")); });
  gateway.on(`POST /api/cards/1/${route}`, () => held);
  return { answer: () => answer(), refuse: () => refuse() };
};
type Card = ReturnType<typeof useCard>;
const SENDS = [
  { name: "a message to the handler", route: "handler", send: (c: Card) => c.tell(), act: (c: Card) => c.telling, body: { text: "Voir." } },
  { name: "a reply", route: "journal", send: (c: Card) => c.reply({ kind: "answer", to: 14 }), act: (c: Card) => c.replying, body: { kind: "answer", to: 14, text: "Voir." } },
];
for (const { name, route, send, act, body } of SENDS) {
  test(`${name} leaves the field as it is sent: the thread may draw it before the send is answered, and what is written meanwhile stays`, async () => {
    gateway.on("GET /api/cards/1", { seen: 1 });
    const { answer } = hold(route);
    const { result, unmount } = await mountComposable(() => useCard(ref("1")));
    result.message.value = "Voir."; result.files.value = [new File(["bonjour"], "n.txt")];
    const going = send(result);
    await settle();
    gateway.on("GET /api/cards/1", { seen: 2 });
    await result.refresh();   // what the change stream asks (ADR 0087), the send still unanswered
    assert.equal(result.data.value?.seen, 2, "the card is read again");
    assert.equal(act(result).busy.value, true);
    assert.equal(result.message.value, "");
    assert.deepEqual(result.files.value, []);
    result.message.value = "Et aussi.";
    answer();
    assert.equal(await going, true);
    assert.equal(result.message.value, "Et aussi.");
    assert.deepEqual(gateway.to(`POST /api/cards/1/${route}`).map((c) => c.body), [{ ...body, files: [{ name: "n.txt", data: "Ym9uam91cg==" }] }]);
    await unmount();
  });

  test(`${name} refused comes back in the field with its files, before what was written since`, async () => {
    gateway.on("GET /api/cards/1", {});
    const { refuse } = hold(route);
    const { result, unmount } = await mountComposable(() => useCard(ref("1")));
    const [first, second] = [new File(["1"], "1.txt"), new File(["2"], "2.txt")];
    result.message.value = "Voir. "; result.files.value = [first];
    const going = send(result);
    await settle();
    result.message.value = "Et aussi."; result.files.value = [second];
    refuse();
    assert.equal(await going, false);
    assert.equal(act(result).failure.value, "carte archivée");
    assert.equal(result.message.value, "Voir. \n\nEt aussi.");
    assert.deepEqual(result.files.value, [first, second]);
    await unmount();
  });
}

test("667:C2 667:C7 the reason goes with the archiving; after a refusal the next send carries it again", async () => {
  gateway.on("GET /api/cards/1", { card: { board: "" } });
  let sent = 0;
  gateway.on("POST /api/cards/1/archive", () => { if (++sent === 1) throw gateway.failure(409, "la carte est au travail"); return {}; });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  await result.archive("en double");
  assert.match(result.failure.value, /au travail/);
  assert.deepEqual(gateway.to("POST /api/cards/1/archive").at(-1)!.body, { reason: "en double" });
  await result.archive("en double");
  assert.equal(result.failure.value, "");
  assert.deepEqual(gateway.to("POST /api/cards/1/archive").map((c) => c.body), [{ reason: "en double" }, { reason: "en double" }]);
  assert.deepEqual(nuxt.navigations, ["/observability/cards"]);
  await settle();
  await unmount();
});

test("who left while the card was being archived stays where they went", async () => {
  gateway.on("GET /api/cards/1", { card: { board: "" } });
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  assert.deepEqual(await ledOnceGone("POST /api/cards/1/archive", {}, () => result.archive("en double")), []);
  await unmount();
});
