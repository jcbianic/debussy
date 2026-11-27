import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDiffMove } from "./cardDiffMove.ts";
import { cardDiffContents } from "./cardDiffContents.ts";
import type { CardChange, CardDiffSource } from "./cards.ts";

const file = (path: string, nature: CardChange["nature"] = "source"): CardChange => ({ path, nature, kind: "edit", added: 1, removed: 0, rows: [], truncated: false, comments: [], repository: "app" });
const FILES = [file("core/cli/a.py"), file("core/console/b.vue"), file("core/domain/c.py"), file("core/domain/d.lock", "generated")];
const contents = (filter = "") => cardDiffContents(FILES, [{ repository: "app" } as CardDiffSource], { by: "module", filter, toggled: new Set(), queue: [] });
const at = (path: string | null) => ({ open: FILES.find((f) => f.path === path) ?? null });

test("a file step follows the order shown and stops at the ends, saying which end", () => {
  const c = contents();
  assert.equal(cardDiffMove(c, at("core/cli/a.py"), { file: 1 }).to?.path, "core/console/b.vue");
  assert.equal(cardDiffMove(c, at("core/domain/c.py"), { file: -1 }).to?.path, "core/console/b.vue");
  assert.deepEqual(cardDiffMove(c, at("core/domain/c.py"), { file: 1 }), { to: null, row: null, said: "last" });
  assert.deepEqual(cardDiffMove(c, at("core/cli/a.py"), { file: -1 }), { to: null, row: null, said: "first" });
});

test("the folded generated file is skipped, and the open file with nothing before it starts the walk", () => {
  const c = contents();
  assert.equal(cardDiffMove(c, at("core/domain/d.lock"), { file: -1 }).to?.path, "core/domain/c.py", "from the folded file, back to what is shown before it");
  assert.equal(cardDiffMove(c, at("core/domain/d.lock"), { file: 1 }).said, "last");
  assert.equal(cardDiffMove(c, at(null), { file: 1 }).to?.path, "core/cli/a.py");
});

test("from a file the filter hides, the step restarts from its place among every file", () => {
  const c = contents("domain");
  assert.deepEqual(c.order.map((e) => e.change.path), ["core/domain/c.py"]);
  assert.equal(cardDiffMove(c, at("core/console/b.vue"), { file: 1 }).to?.path, "core/domain/c.py");
  assert.equal(cardDiffMove(c, at("core/console/b.vue"), { file: -1 }).said, "first");
});

test("nothing shown, nothing to go to and nothing said", () => {
  assert.deepEqual(cardDiffMove(contents("zzz"), at("core/cli/a.py"), { file: 1 }), { to: null, row: null, said: null });
});
