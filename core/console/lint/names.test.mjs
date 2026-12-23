// What the files say decides what `pnpm lint` reads again (eslint.config.mjs).
import { test } from "node:test";
import assert from "node:assert/strict";
import { foreign, said } from "./names.mjs";

test("a text says its words, wherever they stand, and the component of each tag, however it is spelled", () => {
  const names = said([`<session-link v-if="isMine(session)" :to="\`/\${PLACE}\`" @click="open">{{ shown.length }}</session-link>`, "<BaseFold /><uButton2 /><LazyBoardTile /><lazy-card-tile />"]);
  for (const name of ["isMine", "PLACE", "open", "shown", "SessionLink", "BaseFold", "UButton2", "LazyBoardTile", "BoardTile", "LazyCardTile", "CardTile"]) assert.ok(names.has(name), name);
  assert.ok(!names.has("LazyBaseFold"));
});

test("a layer's name is foreign once another layer says it, whoever owns it then", () => {
  const layers = [["card", ["const label = cardPath(1);"]], ["board", ["<CardTile :label />"]]];
  assert.deepEqual(foreign([["cardPath", "card"], ["label", "card"], ["CardTile", "board"]], layers), [["label", "card"]]);
  assert.deepEqual(foreign([["cardPath", "board"], ["label", "queue"], ["CardTile", "card"]], layers), [["cardPath", "board"], ["label", "queue"], ["CardTile", "card"]]);
});
