import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { DocumentList, DocumentRead } from "../utils/agentDocuments.ts";
import { useAgentDocuments } from "./useAgentDocuments.ts";

startEach(import.meta.url);

const list = {
  agent: "architect",
  owns: [{ path: "repo:docs/architecture", mode: "shared", present: true, where: "" }],
  documents: [{ path: "repo:docs/architecture/overview.md", name: "overview.md", mode: "shared", size: 20, modified: "2026-11-17T10:00:00Z" }],
} as DocumentList;
const read = (text: string, edits: DocumentRead["edits"] = []) =>
  ({ agent: "architect", path: "repo:docs/architecture/overview.md", name: "overview.md", mode: "shared", text, modified: "2026-11-17T10:00:00Z", edits }) as DocumentRead;

test("nothing is read while the tab is hidden; shown, the paths and their documents are", async () => {
  gateway.on("GET /api/agents/architect/documents", () => list);
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentDocuments(ref("architect"), shown));
  assert.equal(gateway.to("GET /api/agents/architect/documents").length, 0);
  shown.value = true;
  await settle();
  assert.equal(result.list.value?.documents[0]?.name, "overview.md");
  await unmount();
});

test("a document is opened by its path, and closed by an empty one", async () => {
  gateway.on("GET /api/agents/architect/documents", () => list);
  gateway.on("GET /api/agents/architect/documents/read", () => read("# Vue\n"));
  const { result, unmount } = await mountComposable(() => useAgentDocuments(ref("architect"), ref(true)));
  assert.equal(await result.open("repo:docs/architecture/overview.md"), true);
  assert.deepEqual(gateway.to("GET /api/agents/architect/documents/read")[0]?.query, { path: "repo:docs/architecture/overview.md" });
  assert.equal(result.doc.value?.text, "# Vue\n");
  await result.open("");
  assert.equal(result.doc.value, null);
  await unmount();
});

test("an edit starts from the text, is written straight in the file, then the document is shown as the file says it", async () => {
  gateway.on("GET /api/agents/architect/documents", () => list);
  gateway.on("GET /api/agents/architect/documents/read", () => read("# Vue\n"));
  gateway.on("PUT /api/agents/architect/documents", () => read("# Revu\n", [{ at: "2026-11-18T09:30:00Z", by: "director", size: 7 }]));
  const { result, unmount } = await mountComposable(() => useAgentDocuments(ref("architect"), ref(true)));
  assert.equal(await result.save(), false);   // nothing open, nothing being edited
  await result.open("repo:docs/architecture/overview.md");
  result.edit(true);
  assert.deepEqual([result.editing.value, result.draft.value], [true, "# Vue\n"]);
  result.draft.value = "# Revu\n";
  assert.equal(await result.save(), true);
  assert.deepEqual(gateway.to("PUT /api/agents/architect/documents")[0]?.body, { path: "repo:docs/architecture/overview.md", text: "# Revu\n" });
  assert.deepEqual([result.editing.value, result.doc.value?.text, result.doc.value?.edits.length], [false, "# Revu\n", 1]);
  result.edit(true);
  result.edit(false);
  assert.deepEqual([result.editing.value, result.draft.value], [false, ""]);
  await unmount();
});

test("a refusal of the brick stays in failure and the draft is kept", async () => {
  gateway.on("GET /api/agents/architect/documents", () => list);
  gateway.on("GET /api/agents/architect/documents/read", () => read("# Vue\n"));
  gateway.on("PUT /api/agents/architect/documents", () => { throw gateway.failure(422, "trop gros"); });
  const { result, unmount } = await mountComposable(() => useAgentDocuments(ref("architect"), ref(true)));
  await result.open("repo:docs/architecture/overview.md");
  result.edit(true);
  result.draft.value = "x";
  assert.equal(await result.save(), false);
  assert.deepEqual([result.editing.value, result.draft.value], [true, "x"]);
  assert.ok(result.failure.value);
  await unmount();
});
