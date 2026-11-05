import assert from "node:assert/strict";
import test from "node:test";
import { aboutFile, BOARD_AGENT, boardScope, inScope } from "./useChatDock.ts";
import { newThreadId } from "../utils/mail.ts";

// Le filtre de ThreadList (proposition 2026-11-04-d24) : un board ne liste que ses fils, le dock ouvert d'ailleurs les garde tous.
const threads = [
  { id: "dept-governor-20261104-090000" }, { id: "board-self-20261104-153000" }, { id: "proposal-2026-11-04-d24" },
  { id: "board-self-20261103-101500" }, { id: "board-selfish-20261104-120000" }, { id: "unblock-card-proposal-2026-11-04-d9" },
];

test("sans portée, tous les fils, dans le même ordre, sans toucher la liste d'origine", () => {
  const all = inScope(threads, null);
  assert.deepEqual(all, threads);
  assert.notEqual(all, threads);
});

test("depuis le board Auto-amélioration, seulement ses fils board-self-*", () => {
  assert.deepEqual(inScope(threads, boardScope("self")).map((t) => t.id), ["board-self-20261104-153000", "board-self-20261103-101500"]);
});

test("une nouvelle discussion du board naît board-self-<horodatage>, chez AIOps, et entre dans la portée", () => {
  const id = newThreadId(boardScope("self").slice(0, -1), new Date("2026-11-04T14:30:00Z"));
  assert.equal(id, "board-self-20261104-153000");
  assert.equal(inScope([{ id }], boardScope("self")).length, 1);
  assert.equal(BOARD_AGENT, "ops");
});

// « Discuter de ce fichier » : le brouillon du premier message nomme le fichier, et le fil qui en naît reste dans la portée du board.
test("aboutFile nomme le fichier entre backticks, sur une ligne", () => {
  assert.equal(
    aboutFile("operating/pipeline.json"),
    "Fichier : `operating/pipeline.json` (board Auto-amélioration, lecture seule ; un changement passe par une carte et son Go).",
  );
  assert.equal(aboutFile("operating/pipeline.json").includes("\n"), false);
});

test("un fil né de ce brouillon est board-self-<horodatage>, dans la portée du board, chez AIOps", () => {
  const id = newThreadId(boardScope("self").slice(0, -1), new Date("2026-11-05T09:05:07Z"));
  assert.equal(id, "board-self-20261105-100507");
  assert.deepEqual(inScope([{ id }, { id: "dept-governor-20261105-090000" }], boardScope("self")), [{ id }]);
  assert.equal(BOARD_AGENT, "ops");
});
