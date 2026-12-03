import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Contract from "./Contract.vue";
import type { CardContract } from "../../utils/cards";

const cell = (proof: "test" | "capture" | "structure") => ({ proof, state: "promised" as const, found: [], missing: [], why: "" as const, tests: [] as string[], shots: [] as never[] });
const CONTRACT: CardContract = {
  type: "framing", criteria: 3, promised: 4, commit: "", tickets: 0, promise: null, outside: [], structure: {},
  rows: [
    { id: "C2", text: "La clé se lit au dépôt", cells: [cell("test"), cell("capture")], tickets: [] },
    { id: "C1", text: "Rien n'est écrit sur refus", cells: [cell("test")], tickets: [] },
    { id: "C3", text: "La structure tient", cells: [cell("structure")], tickets: [] },
  ],
};

test("a row per criterion, in the order of the view, with its identifier and its title", async () => {
  const { findAll } = await mount(Contract, { card: "7", contract: CONTRACT });
  const rows = findAll("[data-test=card-contract-row]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-criterion")), ["C2", "C1", "C3"]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-test=card-contract-text]")!.textContent?.trim()), ["La clé se lit au dépôt", "Rien n'est écrit sur refus", "La structure tient"]);
});

test("the columns are Test, Capture and Structure", async () => {
  const { findAll } = await mount(Contract, { card: "7", contract: CONTRACT });
  assert.deepEqual(findAll("[data-test=card-contract-head]").map((h) => h.textContent?.trim()), ["Test", "Capture", "Structure"]);
});

test("a promised proof is an empty cell with an icon and the word « promis »; one not promised is a dash with no word", async () => {
  const { find } = await mount(Contract, { card: "7", contract: CONTRACT });
  const row = find("[data-criterion=C2]")!;
  const promised = (p: string) => row.querySelector(`[data-test=card-contract-cell-${p}]`)!;
  assert.equal(promised("test").getAttribute("data-state"), "promised");
  assert.match(promised("test").textContent ?? "", /promis/);
  assert.ok(promised("test").querySelector("svg, [class*=i-lucide], .iconify, span[class]"), "an icon");
  assert.equal(promised("capture").getAttribute("data-state"), "promised");
  const none = promised("structure");
  assert.equal(none.getAttribute("data-state"), "none");
  assert.equal(none.textContent?.trim(), "–");
  assert.doesNotMatch(none.textContent ?? "", /promis/);
});

test("it draws the view it is given and nothing else: another view, another grid", async () => {
  const { findAll } = await mount(Contract, { card: "7", contract: { ...CONTRACT, criteria: 1, promised: 1, rows: [CONTRACT.rows[2]!] } });
  assert.deepEqual(findAll("[data-test=card-contract-row]").map((r) => r.getAttribute("data-criterion")), ["C3"]);
});

test("with a plan the Ticket column names the tickets of each row, and the size of the promise stands beside the grid", async () => {  // 311:C12
  const planned: CardContract = {
    ...CONTRACT, tickets: 2, promise: { bricks: 3, edges: 1, interfaces: 0 },
    rows: CONTRACT.rows.map((r, i) => ({ ...r, tickets: i === 0 ? ["T1", "T2"] : i === 1 ? ["T1"] : [] })),
  };
  const { find, findAll } = await mount(Contract, { card: "7", contract: planned });
  assert.equal(findAll("[data-test=card-contract-head]").at(-1)?.textContent?.trim(), "Ticket");
  const cells = findAll("[data-test=card-contract-row]").map((r) => r.querySelector("[data-test=card-contract-tickets]")!.textContent?.trim());
  assert.deepEqual(cells, ["T1, T2", "T1", "–"]);
  const size = find("[data-test=card-contract-promise]")!.textContent ?? "";
  assert.match(size, /3 briques/);
  assert.match(size, /1 arête,/);  // singular, not "1 arêtes"
  assert.match(size, /0 interface$/);
  assert.match(size, /2 tickets ·/);
});

test("without a plan there is no Ticket column and no size", async () => {  // 311:C12
  const { find, findAll } = await mount(Contract, { card: "7", contract: { ...CONTRACT, tickets: 0, promise: null, rows: CONTRACT.rows.map((r) => ({ ...r, tickets: [] })) } });
  assert.equal(find("[data-test=card-contract-tickets]"), null);
  assert.equal(find("[data-test=card-contract-promise]"), null);
  assert.deepEqual(findAll("[data-test=card-contract-head]").map((h) => h.textContent?.trim()), ["Test", "Capture", "Structure"]);
});

const judged = (state: "verified" | "unproven" | "unmeasured", more = {}): CardContract => ({
  ...CONTRACT, outside: [],
  rows: [{ id: "C3", text: "La structure tient", tickets: ["T1"], cells: [{ proof: "structure", state, found: ["card"], missing: ["+card→board"], why: "", tests: [], shots: [], ...more }] }],
});

test("a Structure cell says its state, with what was found and what is missing", async () => {  // 311:C12
  const { find, unmount } = await mount(Contract, { card: "7", contract: judged("unproven") });
  const c = find("[data-test=card-contract-cell-structure]")!;
  assert.equal(c.getAttribute("data-state"), "unproven");
  assert.match(c.textContent ?? "", /sans preuve/);
  assert.match(find("[data-test=card-contract-found]")!.textContent ?? "", /card/);
  assert.match(find("[data-test=card-contract-missing]")!.textContent ?? "", /\+card→board/);
  unmount();
});

test("a verified cell says « vérifié », and an unmeasured one says why", async () => {  // 311:C12
  const ok = await mount(Contract, { card: "7", contract: judged("verified", { missing: [] }) });
  assert.equal(ok.find("[data-test=card-contract-cell-structure]")!.getAttribute("data-state"), "verified");
  assert.match(ok.find("[data-test=card-contract-cell-structure]")!.textContent ?? "", /vérifié/);
  assert.equal(ok.find("[data-test=card-contract-missing]"), null);
  ok.unmount();
  const un = await mount(Contract, { card: "7", contract: judged("unmeasured", { found: [], missing: [], why: "console" }) });
  assert.match(un.find("[data-test=card-contract-cell-structure]")!.textContent ?? "", /non mesuré : la console/);
  un.unmount();
  const tool = await mount(Contract, { card: "7", contract: judged("unmeasured", { found: [], missing: [], why: "tool" }) });
  assert.match(tool.find("[data-test=card-contract-cell-structure]")!.textContent ?? "", /non mesuré : l'outil/);  // the token is worded, never shown raw
  tool.unmount();
});

test("the outside row names the bricks and the edges, never a file, in a neutral tone", async () => {  // 311:C12
  const contract: CardContract = { ...judged("verified"), outside: [
    { kind: "brick", name: "schema", files: 2, names: [] },
    { kind: "brick", name: "card", files: 0, names: ["+card:Cards.extra"] },
    { kind: "edge", name: "+cli→card", files: 0, names: [] },
    { kind: "brick", name: "cli", files: 1, names: [] },
  ] };
  const { find, findAll, unmount } = await mount(Contract, { contract });
  const row = find("[data-test=card-contract-outside]")!;
  assert.equal(row.getAttribute("data-tone"), "neutral");
  assert.deepEqual(findAll("[data-test=card-contract-outside-item]").map((i) => i.textContent?.replace(/\s+/g, " ").trim()), ["schema · 2 fichiers", "card · +card:Cards.extra", "+cli→card", "cli · 1 fichier"]);
  unmount();
});

test("with nothing outside the plan there is no outside row", async () => {  // 311:C12
  const { find, unmount } = await mount(Contract, { card: "7", contract: judged("verified") });
  assert.equal(find("[data-test=card-contract-outside]"), null);
  unmount();
});

const testCell = (state: "verified" | "unmeasured", more = {}): CardContract => ({
  ...CONTRACT, commit: "abcdef0",
  rows: [{ id: "C1", text: "Rien n'est écrit sur refus", tickets: [], cells: [{ proof: "test", state, found: [], missing: [], why: "", tests: [], shots: [], ...more }] }],
});

test("309:C1 a verified test box shows its icon, its word, the tests and the commit", async () => {
  const { find, unmount } = await mount(Contract, { card: "7", contract: testCell("verified", { tests: ["pytest:t.test_a", "e2e:x.mjs"] }) });
  const c = find("[data-test=card-contract-cell-test]")!;
  assert.equal(c.getAttribute("data-state"), "verified");
  assert.match(c.textContent ?? "", /vérifié/);
  assert.ok(c.querySelector("svg, [class*=i-lucide], .iconify, span[class]"), "an icon");
  assert.match(find("[data-test=card-contract-tests]")!.textContent ?? "", /pytest:t\.test_a, e2e:x\.mjs · au commit abcdef0/);
  unmount();
});

test("309:C1 a test box not run by the fast track reads « non mesuré : la suite rapide »", async () => {
  const { find, unmount } = await mount(Contract, { card: "7", contract: testCell("unmeasured", { why: "fast" }) });
  assert.match(find("[data-test=card-contract-cell-test]")!.textContent ?? "", /non mesuré : la suite rapide/);
  unmount();
});

test("309:C2 a box to see leads to the captures at its step", async () => {
  const shots = [{ type: "screens", version: 2, key: "home", config: "device=mobile", label: "L'accueil" }];
  const contract: CardContract = { ...CONTRACT, rows: [{ id: "C2", text: "deux", tickets: [], cells: [{ proof: "capture", state: "to_see", found: [], missing: [], why: "", tests: [], shots }] }] };
  const { find, unmount } = await mount(Contract, { card: "7", contract });
  const c = find("[data-test=card-contract-cell-capture]")!;
  assert.equal(c.getAttribute("data-state"), "to_see");
  assert.match(c.textContent ?? "", /à voir/);
  const link = find("[data-test=card-contract-shot]")!;
  assert.match(link.textContent ?? "", /L'accueil/);
  assert.equal(link.getAttribute("href") ?? link.getAttribute("to"), "/cards/7?vue=screens#shot=2:home:device%3Dmobile");
  unmount();
});
