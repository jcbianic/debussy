import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { DocumentList, DocumentRead } from "../../utils/agentDocuments.ts";
import Documents from "./Documents.vue";

const list = {
  agent: "architect",
  owns: [
    { path: "repo:docs/architecture", mode: "shared", present: true, where: "" },
    { path: "instance:roadmap", mode: "strict", present: false, where: "il n'y a rien à ce chemin" },
  ],
  documents: [
    { path: "repo:docs/architecture/overview.md", name: "overview.md", mode: "shared", size: 2048, modified: "" },
    { path: "repo:docs/architecture/adr/0001.md", name: "0001.md", mode: "shared", size: 100, modified: "" },
  ],
} as DocumentList;
const doc = { agent: "architect", path: "repo:docs/architecture/overview.md", name: "overview.md", mode: "shared", text: "# Vue d'ensemble\n\nTrois briques.", modified: "", edits: [] } as DocumentRead;
type Mounted = Awaited<ReturnType<typeof mount>>;
const type = async (m: Mounted, text: string) => { const t = m.find("[data-test=agent-documents-question]") as HTMLTextAreaElement; t.value = text; t.dispatchEvent(new Event("input")); await nextTick(); };
const send = (m: Mounted) => m.find("[data-test=agent-documents-ask] [data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
const props = { list, doc: null, editing: false, canAsk: true };

test("each kept path is shown with its mode and its documents, and one that is not there says why", async () => {
  const { findAll, find } = await mount(Documents, props);
  const [arch, roadmap] = findAll("[data-test=agent-documents-group]");
  assert.match(arch!.textContent!, /repo:docs\/architecture[\s\S]*partagé/);
  assert.deepEqual([...arch!.querySelectorAll("[data-test=agent-document]")].map((e) => e.textContent!.replace(/\s+/g, " ").trim()), ["overview.md2 Ko", "adr/0001.md100 o"]);
  assert.match(roadmap!.textContent!, /instance:roadmap[\s\S]*strict[\s\S]*il n'y a rien à ce chemin/);
  assert.ok(find("[data-test=agent-documents-pick]"));
});

test("a document is opened by a click, and drawn as Markdown", async () => {
  const { find, findAll, emitted } = await mount(Documents, props);
  (findAll("[data-test=agent-document-open]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["repo:docs/architecture/overview.md"]]);
  assert.equal(find("[data-test=agent-document-draft]"), null);
  const open = await mount(Documents, { ...props, doc });
  assert.match(open.find("[data-test=agent-document-text]")!.innerHTML, /<h3>Vue d'ensemble<\/h3>/);
  assert.equal(open.find("[data-test=agent-document-name]")!.textContent, "overview.md");
  (open.find("[data-test=agent-document-edit-open]") as HTMLButtonElement).click();
  (open.find("[data-test=agent-document-close]") as HTMLButtonElement).click();
  assert.deepEqual([open.emitted.edit, open.emitted.open], [[[true]], [[""]]]);
});

test("being edited, the document is a text to write, saved or dropped; the last edit of the Director is said", async () => {
  const edited = { ...doc, edits: [{ at: "2026-11-18T09:30:00Z", by: "director", size: 10 }] };
  const { find, emitted } = await mount(Documents, { ...props, doc: edited, editing: true, draft: "# Brouillon" });
  assert.equal((find("[data-test=agent-document-draft]") as HTMLTextAreaElement).value, "# Brouillon");
  assert.match(find("[data-test=agent-document-edit]")!.textContent!, /modifié par le Directeur le 2026-11-18 à 10:30/);
  (find("[data-test=agent-document-save]") as HTMLButtonElement).click();
  (find("[data-test=agent-document-cancel]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.save?.length, emitted.edit], [1, [[false]]]);
});

test("a question is general, or about the document open; an empty one is not sent; an agent that cannot be talked to says so", async () => {
  const general = await mount(Documents, props);
  assert.match(general.find("[data-test=agent-documents-ask]")!.textContent!, /Poser une question à l'agent/);
  assert.equal((general.find("[data-test=agent-documents-ask] button[type=submit]") as HTMLButtonElement).disabled, true);
  await type(general, "Où en est-on ?");
  send(general);
  assert.deepEqual(general.emitted.ask, [["Où en est-on ?", "", []]]);
  const about = await mount(Documents, { ...props, doc });
  assert.match(about.find("[data-test=agent-documents-ask]")!.textContent!, /Poser une question sur overview\.md/);
  await type(about, " Pourquoi trois briques ? ");
  send(about);
  assert.deepEqual(about.emitted.ask, [["Pourquoi trois briques ?", "repo:docs/architecture/overview.md", []]]);
  const mute = await mount(Documents, { ...props, canAsk: false });
  assert.equal(mute.find("[data-test=agent-documents-ask]"), null);
  assert.match(mute.find("[data-test=agent-documents]")!.textContent!, /conversation = true/);
});

test("an agent that keeps nothing says so", async () => {
  const { find } = await mount(Documents, { ...props, list: { agent: "x", owns: [], documents: [] } });
  assert.match(find("[data-test=agent-documents-none]")!.textContent!, /Cet agent ne garde aucun document\.\s*owns/);
});

test("a file dropped on the question goes up with it, and files alone are a question", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const m = await mount(Documents, props);
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  m.find("[data-test=agent-documents-ask] [data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  send(m);
  assert.deepEqual(m.emitted.ask, [["", "", [photo]]]);
});
