import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCard } from "./useCard.ts";

startEach(import.meta.url);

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
  assert.equal(await result.answer({ answers: list, closing: "Merci" }), true);   // with a closing word: one body, the word beside the answers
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

test("the files of a verdict, a reply, a send and a comment go as uploads in base64, and none are sent when there are none", async () => {
  for (const route of ["decisions", "journal", "answers", "comments"]) gateway.on(`POST /api/cards/1/${route}`, {});
  gateway.on("GET /api/cards/1", {});
  const { result, unmount } = await mountComposable(() => useCard(ref("1")));
  const photo = new File([new Uint8Array([0x89, 0x50])], "photo.png", { type: "image/png" });
  const upload = { name: "photo.png", data: "iVA=" };
  assert.equal(await result.decide({ decision: "validation", option: "ok", note: "Voir.", files: [photo] }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").at(-1)!.body, { decision: "validation", option: "ok", note: "Voir.", files: [upload] });
  assert.equal(await result.reply({ kind: "answer", to: 14, text: "Voir.", files: [photo] }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/journal").at(-1)!.body, { kind: "answer", to: 14, text: "Voir.", files: [upload] });
  const answers = [{ artifact: 12, question: "tri", option: "a", note: "" }];
  assert.equal(await result.answer({ answers, files: [photo] }), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/answers").at(-1)!.body, { answers, files: [upload] });
  assert.equal(await result.comment([{ artifact: 40, box: "canal", text: "Voir.", files: [photo] }, { artifact: 40, box: "canal", text: "Sans." }]), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/comments").at(-1)!.body, [{ artifact: 40, box: "canal", text: "Voir.", files: [upload] }, { artifact: 40, box: "canal", text: "Sans." }]);
  await settle();
  await unmount();
});
