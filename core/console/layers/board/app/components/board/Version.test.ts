import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { settle, startEach } from "../../../../../test/composable.ts";
import Versions from "./Versions.vue";

startEach(import.meta.url);

const version = (commit: string, more = {}) => ({ commit, at: "2026-12-25T10:32:00Z", subject: `sujet ${commit}`, body: "", created: false, added: 1, removed: 1, lines: ["@@ -1 +1 @@", "-limit = 2", "+limit = 3"], authors: [], ...more });
const text = (e: Element | null) => e!.textContent!.replace(/\s+/g, " ").trim();

test("677:C2 a version unfolds on its commit, the rest of its message and its lines added and removed; two stay open together", async () => {
  const { findAll } = await mount(Versions, { versions: [version("bbbbbbb", { body: "parce que la file débordait" }), version("aaaaaaa")] });
  assert.equal(findAll("pre.diff").length, 0);
  for (const head of findAll(".disclosure__head")) (head as HTMLButtonElement).click();
  await settle();
  const [first, second] = findAll("[data-test=board-version]");
  assert.match(text(first!.querySelector(".board-version__facts")), /bbbbbbb/);
  assert.match(text(first!.querySelector(".board-version__why")), /parce que la file débordait/);
  assert.equal(second!.querySelector(".board-version__why"), null);
  assert.deepEqual([...first!.querySelectorAll("pre.diff > span")].map((l) => [l.getAttribute("data-kind"), l.textContent!.trim()]), [["hunk", "@@ -1 +1 @@"], ["del", "-limit = 2"], ["add", "+limit = 3"]]);
  assert.ok(second!.querySelector("pre.diff"));
});

test("a version's line says when, what and how much: the date, the message, the lines added and removed", async () => {
  const { findAll } = await mount(Versions, { versions: [version("bbbbbbb", { added: 22, removed: 0 })] });
  const head = findAll(".disclosure__head")[0]!;
  assert.match(text(head.querySelector(".board-version__at")), /^25\/12 \d\d:32$/);
  assert.equal(text(head.querySelector(".board-version__text")), "sujet bbbbbbb");
  const delta = [...head.querySelectorAll(".board-version__delta > span")].map((s) => [s.textContent!.trim(), s.hasAttribute("data-zero")]);
  assert.deepEqual(delta, [["+22", false], ["−0", true]]);
});
