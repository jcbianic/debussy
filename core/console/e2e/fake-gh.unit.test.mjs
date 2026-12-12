// The fake `gh` says what the product reads of a pull request (PULL_FIELDS of core/domain/debussy/git/github.py), one by one and in a list.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const fake = join(dirname(fileURLToPath(import.meta.url)), "fake-gh.py");
const run = (runtime, ...args) => JSON.parse(execFileSync("python3", [fake, ...args], { env: { ...process.env, DEBUSSY_RUNTIME: runtime }, encoding: "utf8" }));
const runtime = () => mkdtempSync(join(tmpdir(), "fake-gh-"));
const URL = "https://github.com/acme/app/pull";

test("pr view says the fields the product reads", () => {
  const p = run(runtime(), "pr", "view", `${URL}/21`, "--json", "x");
  assert.deepEqual([p.state, p.title, p.number, p.url, p.isDraft, p.isCrossRepository], ["OPEN", "Le tableau des cartes", 21, `${URL}/21`, false, false]);
  assert.equal(typeof p.body, "string");
  assert.equal(typeof p.author.login, "string");
});

test("pr view of a pull request the list holds says what the list says of it", () => {
  const p = run(runtime(), "pr", "view", `${URL}/23`, "--json", "x");
  assert.deepEqual([p.number, p.isCrossRepository, p.state], [23, true, "OPEN"]);
});

test("pr list serves open pull requests, one from a fork, one a draft", () => {
  const l = run(runtime(), "pr", "list", "--repo", "acme/app", "--state", "open", "--json", "x");
  assert.ok(l.length >= 3);
  assert.ok(l.some((p) => p.isCrossRepository));
  assert.ok(l.some((p) => p.isDraft));
  assert.ok(l.every((p) => p.state === "OPEN" && p.url === `${URL}/${p.number}` && p.headRefName && p.baseRefName && p.author.login));
});

test("pr list of merged pull requests, or of a head, is empty", () => {
  assert.deepEqual(run(runtime(), "pr", "list", "--repo", "acme/app", "--state", "merged", "--json", "number,mergeCommit"), []);
  assert.deepEqual(run(runtime(), "pr", "list", "-H", "b", "--state", "open", "--json", "number,url"), []);
});

test("a pulls.json address keeps its state, title and branches", () => {
  const r = runtime();
  writeFileSync(join(r, "pulls.json"), JSON.stringify({ [`${URL}/9`]: { state: "MERGED", title: "T", head: "h", base: "b" } }));
  const p = run(r, "pr", "view", `${URL}/9`, "--json", "x");
  assert.deepEqual([p.state, p.title, p.headRefName, p.baseRefName, p.number], ["MERGED", "T", "h", "b", 9]);
});
