// What the files say decides what `pnpm lint` reads again (eslint.config.mjs) and what `pnpm typecheck` leaves of Nuxt's types (scripts/typecheck.mjs).
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { ROOT } from "./debussy.mjs";
import { GIVEN, foreign, lightened, onlySaid, said } from "./names.mjs";
import { generated } from "./nuxt-maps.mjs";

test("a text says its words, wherever they stand, and the component of each tag, however it is spelled", () => {
  const names = said([`<session-link v-if="isMine(session)" :to="\`/\${PLACE}\`" @click="open">{{ shown.length }}</session-link>`, "<BaseFold :is-long /><uButton2 /><LazyBoardTile /><lazy-card-tile /><base-tile-2 />"]);
  for (const name of ["isLong", "BaseTile2", "isMine", "PLACE", "open", "shown", "SessionLink", "BaseFold", "UButton2", "LazyBoardTile", "BoardTile", "LazyCardTile", "CardTile"]) assert.ok(names.has(name), name);
  assert.ok(!names.has("LazyBaseFold"));
});

test("a layer's name is foreign once another layer says it, whoever owns it then", () => {
  const layers = [["card", ["const label = cardPath(1);"]], ["board", ["<CardTile :label />"]]];
  assert.deepEqual(foreign([["cardPath", "card"], ["label", "card"], ["CardTile", "board"]], layers), [["label", "card"]]);
  assert.deepEqual(foreign([["cardPath", "board"], ["label", "queue"], ["CardTile", "card"]], layers), [["cardPath", "board"], ["label", "queue"], ["CardTile", "card"]]);
});

test("what the templates are given and none says leaves the types, and nothing else does", () => {
  const names = new Set(["isMine", "BaseFold"]);
  assert.equal(onlySaid("types/imports.d.ts", `declare global {
  const useHidden: typeof import('../x').useHidden
}
declare module 'vue' {
  interface ComponentCustomProperties {
    readonly isMine: UnwrapRef<typeof import('../x')['isMine']>
    readonly useHidden: UnwrapRef<typeof import('../x')['useHidden']>
  }
}
`, names), `declare global {
  const useHidden: typeof import('../x').useHidden
}
declare module 'vue' {
  interface ComponentCustomProperties {
    readonly isMine: UnwrapRef<typeof import('../x')['isMine']>
  }
}
`);
  assert.equal(onlySaid("types/components.d.ts", `interface _GlobalComponents {
  BaseFold: typeof import("../Fold.vue")['default']
  SessionLink: typeof import("../Link.vue")['default']
  LazyBaseFold: LazyComponent<typeof import("../Fold.vue")['default']>
}
`, names), `interface _GlobalComponents {
  BaseFold: typeof import("../Fold.vue")['default']
}
`);
});

test("Nuxt still gives the templates one name a line, in the form taken out: another would leave its types whole, and the type check a fifth heavier", () => {
  for (const file of Object.keys(GIVEN)) assert.notEqual(onlySaid(file, generated(file), new Set()), generated(file), file);
});

test("Nuxt's types are light while they are checked, and whole again once the check is over: the editor reads them", (t) => {
  const texts = { "types/components.d.ts": `  BaseFold: typeof import("x")['default']\n  Nobodys: typeof import("y")['default']\n`, "types/imports.d.ts": "    readonly nobodys: UnwrapRef<typeof import('../x')['nobodys']>\n" };
  const nuxt = mkdtempSync(join(tmpdir(), "debussy-types-")), holds = () => Object.keys(texts).map((file) => readFileSync(join(nuxt, file), "utf8"));
  t.after(() => rmSync(nuxt, { recursive: true }));
  mkdirSync(join(nuxt, "types"));
  for (const [file, text] of Object.entries(texts)) writeFileSync(join(nuxt, file), text);
  const whole = lightened(nuxt, [ROOT]);
  assert.deepEqual(holds(), [`  BaseFold: typeof import("x")['default']\n`, ""]);
  whole();
  assert.deepEqual(holds(), Object.values(texts));
});
