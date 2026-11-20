import { test } from "node:test";
import assert from "node:assert/strict";
import { ORGANISATION_COMMANDS, organisationActs, organisationView, organisationViewQuery } from "./organisation.ts";

test("its view is the URL's, else the one kept from the last visit, else the posts", () => {
  assert.equal(organisationView({ view: "departments" }, "list"), "departments");
  assert.equal(organisationView({}, "list"), "list");
  assert.equal(organisationView({ view: "autre" }, "autre"), "posts");
  assert.deepEqual(organisationViewQuery("list"), { view: "list" });
});

test("the former views lead to the ones that stay: the tree to the departments, the constellation to the posts, from the URL or from the kept view", () => {
  assert.equal(organisationView({ view: "tree" }, ""), "departments");
  assert.equal(organisationView({ view: "constellation" }, ""), "posts");
  assert.equal(organisationView({ view: ["tree"] }, "list"), "departments");
  assert.equal(organisationView({}, "tree"), "departments");
  assert.equal(organisationView({}, "constellation"), "posts");
  assert.equal(organisationView({ view: "list" }, "tree"), "list");
});

test("a command per view, each showing it: p, d and l", () => {
  assert.deepEqual(ORGANISATION_COMMANDS.list.map((c) => c.keys![0]), ["p", "d", "l"]);
  const shown: string[] = [];
  const acts = organisationActs((v) => shown.push(v));
  for (const c of ORGANISATION_COMMANDS.list) acts[c.id]!();
  assert.deepEqual(shown, ["posts", "departments", "list"]);
});
