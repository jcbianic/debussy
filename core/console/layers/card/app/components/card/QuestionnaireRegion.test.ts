import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { COURSE, detail, QUESTIONS_DONE } from "../../../test/fixtures.ts";
import type { CardDetail } from "../../utils/cards.ts";
import QuestionnaireRegion from "./QuestionnaireRegion.vue";

startEach(import.meta.url);

const by = (actor: string) => ({ ...QUESTIONS_DONE, versions: QUESTIONS_DONE.versions.map((v) => ({ ...v, deposits: v.deposits.map((d) => ({ ...d, questions: d.questions.map((q) => ({ ...q, answer: q.answer && { ...q.answer, actor } })) })) })) });
const gesture = async (more: Partial<CardDetail>, actor = "director:ines") => {
  gateway.on("GET /api/cards/1", detail(more));
  gateway.on("GET /api/director/persona", { key: "director:ines", name: "Inès Haddad", has_avatar: false });
  const { find, unmount } = await mount(QuestionnaireRegion, { card: "1", shelf: by(actor), busy: false, failure: "" });
  await settle();
  const said = find("[data-test=card-edit]")?.textContent?.trim();
  unmount();
  return said;
};

test("before the verdict, the answers are changed by whoever reads them, named by whose they are (UX 42)", async () => {
  assert.equal(await gesture({ course: [] }), "Modifier mes réponses");
  assert.equal(await gesture({ course: [] }, "director:camille"), "Modifier les réponses");
});

test("once the verdict they prepare is taken, or the card is delivered, nothing changes them (UX 42)", async () => {
  assert.equal(await gesture({ course: COURSE }), undefined);
  assert.equal(await gesture({ course: [], outcome: "success" }), undefined);
});
