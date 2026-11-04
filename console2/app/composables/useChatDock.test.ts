import assert from "node:assert/strict";
import test from "node:test";
import { BOARD_AGENT, boardScope, inScope } from "./useChatDock.ts";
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
