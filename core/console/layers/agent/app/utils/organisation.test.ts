import { test } from "node:test";
import assert from "node:assert/strict";
import { ORGANISATION_COMMANDS, agentConstellation, organisationActs, organisationView, organisationViewQuery } from "./organisation.ts";

test("its view is the URL's, else the one kept from the last visit, else the posts", () => {
  assert.equal(organisationView({ view: "tree" }, "constellation"), "tree");
  assert.equal(organisationView({}, "constellation"), "constellation");
  assert.equal(organisationView({ view: "autre" }, "autre"), "posts");
  assert.deepEqual(organisationViewQuery("list"), { view: "list" });
});

test("a command per view, each showing it", () => {
  assert.deepEqual(ORGANISATION_COMMANDS.list.map((c) => c.keys![0]), ["p", "d", "a", "c", "l"]);
  const shown: string[] = [];
  const acts = organisationActs((v) => shown.push(v));
  for (const c of ORGANISATION_COMMANDS.list) acts[c.id]!();
  assert.deepEqual(shown, ["posts", "departments", "tree", "constellation", "list"]);
});

test("the constellation: a sector per department as wide as its agents are many, a ring per depth", () => {
  const departments = [
    { department: "Tech", agents: [{ id: "ravel", depth: 0 }, { id: "satie", depth: 1 }, { id: "faure", depth: 1 }] },
    { department: "", agents: [{ id: "lili", depth: 0 }] },
  ];
  const tree = [{ id: "lili", depth: 0 }, { id: "ravel", depth: 0 }, { id: "faure", depth: 1 }, { id: "satie", depth: 1 }];
  const { stars, sectors, rings } = agentConstellation(departments, tree, 400);
  assert.equal(rings.length, 2);
  assert.ok(Math.abs(sectors[0]!.to - (3 / 4) * 2 * Math.PI) < 1e-9 && Math.abs(sectors[1]!.to - 2 * Math.PI) < 1e-9);
  const star = (id: string) => stars.find((s) => s.id === id)!;
  assert.deepEqual([star("ravel").ring, star("satie").ring, star("lili").sector], [0, 1, 1]);
  const r = (s: { x: number; y: number }) => Math.hypot(s.x - 200, s.y - 200);
  assert.ok(Math.abs(r(star("satie")) - rings[1]!) < 1e-9 && Math.abs(r(star("ravel")) - rings[0]!) < 1e-9);
});
