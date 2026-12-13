import { test } from "node:test";
import assert from "node:assert/strict";
import { planBoardPath, planColumns, planCut, planReadKey, planTriageCut, planCutQuery, planPath, planRecruit, planRecruitQuery, planRows, planTab, planTabQuery, planTabs } from "./planAddress.ts";
import { PLAN_COMMANDS } from "./planCommands.ts";
import { CONSOLE_COMMANDS } from "../../../../app/utils/keys.ts";
import { tongueOf } from "../../../../test/i18n.ts";

test("the page is /plan, and its view is read from ?vue=, an odd value being the triage", () => {
  assert.equal(planPath(), "/plan");
  assert.equal(planTab({}), "tri");
  assert.equal(planTab({ vue: "route" }), "route");
  assert.equal(planTab({ vue: ["route", null] }), "route");
  assert.equal(planTab({ vue: "autre" }), "tri");
});

test("the triage has a plain address, the road its own", () => {
  assert.deepEqual(planTabQuery("tri"), {});
  assert.deepEqual(planTabQuery("route"), { vue: "route" });
});

test("the tabs are the triage then the road, each a link to its address", () => {
  assert.deepEqual(planTabs(tongueOf("fr")), [{ id: "tri", to: "/plan", label: "À trier" }, { id: "route", to: "/plan?vue=route", label: "Feuille de route" }]);
});

test("no key of the page meets a key of the global map, the console's gestures or another command of the page", () => {
  const taken = ["g h", "g o", "g s", "g c", "g k", "g p", "u", "c", "/", "?", "meta+k", "meta+b", "meta+shift+b"];
  const own = PLAN_COMMANDS.list.flatMap((c) => c.keys ?? []);
  assert.equal(new Set(own).size, own.length);
  for (const k of own) assert.ok(!taken.includes(k) && !k.startsWith("g "), `${k} is taken`);
  // The two exceptions: j / k of the home's panel (`thread.next`, `thread.prev`) share the page's own j / k; the page's commands come first (`keys.ts:87`), so on this page they win.
  for (const [id, c] of Object.entries(CONSOLE_COMMANDS)) if (id !== "thread.next" && id !== "thread.prev") for (const k of c.keys) assert.ok(!own.includes(k));
});

test("the page declares the keys of the sorting: rank, clarify, merge, drop, undo, next, previous, capture", () => {
  const keys = Object.fromEntries(PLAN_COMMANDS.list.map((c) => [c.id, c.keys]));
  assert.deepEqual(keys, {
    "plan.rank": ["r"], "plan.clarify": ["p"], "plan.merge": ["m"], "plan.drop": ["x"], "plan.undo": ["z"],
    "plan.next": ["j"], "plan.previous": ["k"], "plan.capture": ["n"],
  });
});

test("the cut of the road is read from ?coupe= and written back as it was, the plain one having no mark", () => {
  assert.deepEqual(planCut({}), { columns: "horizon", rows: "none", scope: "all", boards: [] });
  assert.deepEqual(planCut({ coupe: "horizon:none:all" }), { columns: "horizon", rows: "none", scope: "all", boards: [] });
  assert.deepEqual(planCut({ coupe: "release:feature" }), { columns: "release", rows: "feature", scope: "all", boards: [] });
  assert.deepEqual(planCut({ coupe: ["release:board:feature:3", null] }), { columns: "release", rows: "board", scope: "feature:3", boards: [] });
  assert.deepEqual(planCut({ coupe: "n'importe quoi" }), { columns: "horizon", rows: "none", scope: "all", boards: [] });
  assert.deepEqual(planCutQuery({ columns: "horizon", rows: "none", scope: "all", boards: [] }), {});
  for (const cut of [{ columns: "release", rows: "feature", scope: "all", boards: [] }, { columns: "horizon", rows: "board", scope: "feature:3", boards: [] }])
    assert.deepEqual(planCut(planCutQuery(cut)), cut);
});

test("the road's address carries the cut beside the view", () => {
  assert.equal(planTabs(tongueOf("fr"), { columns: "release", rows: "none", scope: "all", boards: [] })[1]!.to, "/plan?vue=route&coupe=release%3Anone%3Aall");
});

test("the road offers its three groupings as links that keep its view, the one in force marked", () => {
  const fr = tongueOf("fr");
  const none = planRows(fr, { columns: "horizon", rows: "none", scope: "all", boards: [] });
  assert.deepEqual(none.map((r) => [r.label, r.to, r.active]), [
    ["Libre", "/plan?vue=route", true],
    ["Par feature", "/plan?vue=route&coupe=horizon%3Afeature%3Aall", false],
    ["Par board", "/plan?vue=route&coupe=horizon%3Aboard%3Aall", false],
  ]);
  assert.deepEqual(planRows(fr, { columns: "horizon", rows: "feature", scope: "all", boards: [] }).map((r) => r.active), [false, true, false]);
});

test("the road offers its two axes of columns as links that keep its view and its rows, the one in force marked", () => {
  const fr = tongueOf("fr");
  assert.deepEqual(planColumns(fr, { columns: "horizon", rows: "feature", scope: "all", boards: [] }).map((c) => [c.label, c.to, c.active]), [
    ["Horizon", "/plan?vue=route&coupe=horizon%3Afeature%3Aall", true],
    ["Release", "/plan?vue=route&coupe=release%3Afeature%3Aall", false],
  ]);
  assert.deepEqual(planColumns(fr, { columns: "release", rows: "none", scope: "all", boards: [] }).map((c) => [c.to, c.active]), [["/plan?vue=route", false], ["/plan?vue=route&coupe=release%3Anone%3Aall", true]]);
});

test("346:C2 the recruit whose conversation is open is read from ?recrue=, none being the empty id", () => {
  assert.equal(planRecruit({}), "");
  assert.equal(planRecruit({ recrue: "satie" }), "satie");
  assert.equal(planRecruit({ recrue: ["satie", null] }), "satie");
  assert.equal(planRecruit({ recrue: "" }), "");
  assert.deepEqual(planRecruitQuery("satie"), { recrue: "satie" });
  assert.deepEqual(planRecruitQuery(""), {});
});

test("346:C2 the tabs keep the open conversation in their links", () => {
  const fr = tongueOf("fr");
  assert.deepEqual(planTabs(fr, undefined, "satie").map((t) => t.to), ["/plan?recrue=satie", "/plan?vue=route&recrue=satie"]);
  assert.deepEqual(planTabs(fr).map((t) => t.to), ["/plan", "/plan?vue=route"]);
});

test("491:C1 the plain address limits nothing: no board, and the plain cut", () => {
  assert.deepEqual(planCut({}), { columns: "horizon", rows: "none", scope: "all", boards: [] });
  assert.deepEqual(planCut({ board: "" }).boards, []);
  assert.deepEqual(planCut({ board: "a b,;" }).boards, []);
  assert.deepEqual(planCutQuery(planCut({})), {});
});

test("491:C2 the boards of a group are written in the address, once each, and read back", () => {
  const cut = planCut({ board: "rr0xwy,trhh78,re8xa0,rr0xwy" });
  assert.deepEqual(cut.boards, ["rr0xwy", "trhh78", "re8xa0"]);
  assert.deepEqual(planCutQuery(cut), { board: "rr0xwy,trhh78,re8xa0" });
  assert.deepEqual(planCut(planCutQuery({ ...cut, columns: "release", rows: "board" })), { ...cut, columns: "release", rows: "board" });
});

test("491:C5 the scope is kept from a tab to the other and from a cut to another", () => {
  const fr = tongueOf("fr");
  const cut = planCut({ board: "p,q", coupe: "release:feature" });
  const [tri, route] = planTabs(fr, cut);
  assert.equal(tri!.to, "/plan?board=p%2Cq");
  assert.equal(route!.to, "/plan?vue=route&coupe=release%3Afeature%3Aall&board=p%2Cq");
  for (const r of [...planRows(fr, cut), ...planColumns(fr, cut)]) assert.ok(r.to.includes("board=p%2Cq"), r.to);
  assert.deepEqual(planTriageCut(cut), { columns: "horizon", rows: "none", scope: "all", boards: ["p", "q"] });
});

test("491:C7 the board's page opens the plan limited to it", () => {
  assert.equal(planBoardPath("rr0xwy"), "/plan?board=rr0xwy");
});

test("a read is keyed `plan` at the plain cut and by its query otherwise, the boards among it", () => {
  assert.equal(planReadKey(planCut({})), "plan");
  assert.notEqual(planReadKey(planCut({ board: "p" })), "plan");
  assert.notEqual(planReadKey(planCut({ board: "p" })), planReadKey(planCut({ board: "q" })));
});
