import { test } from "node:test";
import assert from "node:assert/strict";
import { askLabel, documentGroups, documentRelative, documentSize, lastEdit, modeHint, modeLabel } from "./agentDocuments.ts";

const owns = [
  { path: "repo:docs/architecture", mode: "shared", present: true, where: "" },
  { path: "instance:roadmap", mode: "strict", present: false, where: "il n'y a rien à ce chemin" },
];
const doc = (path: string) => ({ path, name: path.split("/").at(-1)!, mode: "shared", size: 1, modified: "" });

test("each document is under the kept path that holds it, in the order the agent declares its paths", () => {
  const groups = documentGroups({ owns, documents: [doc("instance:roadmap/q1.md"), doc("repo:docs/architecture/adr/1.md"), doc("repo:docs/architecture/a.md")] });
  assert.deepEqual(groups.map((g) => [g.owned.path, g.documents.map((d) => d.path)]), [
    ["repo:docs/architecture", ["repo:docs/architecture/adr/1.md", "repo:docs/architecture/a.md"]], ["instance:roadmap", ["instance:roadmap/q1.md"]],
  ]);
  assert.deepEqual(documentGroups({ owns, documents: [] }).map((g) => g.documents.length), [0, 0]);   // a path with no document is still shown
});

test("a document is named from the folder it is under, or whole when the kept path is the file", () => {
  assert.equal(documentRelative(doc("repo:docs/architecture/adr/1.md"), owns[0]!), "adr/1.md");
  assert.equal(documentRelative(doc("repo:docs/a.md"), { path: "repo:docs/a.md" }), "repo:docs/a.md");
});

test("a mode, a size and the last edit are said in words", () => {
  assert.deepEqual([modeLabel("shared"), modeLabel("strict")], ["partagé", "strict"]);
  assert.match(modeHint("strict"), /ne le lisent pas/);
  assert.match(modeHint("shared"), /le lisent, sans l'écrire/);
  assert.deepEqual([documentSize(300), documentSize(2048), documentSize(1024)], ["300 o", "2 Ko", "1 Ko"]);
  assert.equal(lastEdit([], "UTC"), "");
  assert.equal(lastEdit([{ at: "2026-11-18T09:30:00Z" }], "UTC"), "modifié par le Directeur le 2026-11-18 à 09:30");
  assert.equal(lastEdit([{ at: "2026-11-07T23:30:00Z" }], "Europe/Paris"), "modifié par le Directeur le 2026-11-08 à 00:30");
  assert.equal(askLabel(null), "Poser une question à l'agent");
  assert.equal(askLabel({ name: "overview.md" }), "Poser une question sur overview.md");
});
