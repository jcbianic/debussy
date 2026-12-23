import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, nextTick, onMounted, ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import ConversationRegion from "./ConversationRegion.vue";

startEach(import.meta.url);

const COMPOSER = { surface: "agent-talk", dataTest: "talk", files: true };
const detail = (id: string) => ({ session: { id, name: `talk-${id}`, status: "done", owner: "director" }, runs: [], messages: [] });
const serve = () => {
  for (const id of ["s1", "s2"]) {
    gateway.on(`GET /api/sessions/${id}`, detail(id));
    gateway.on(`GET /api/sessions/${id}/trace`, { runs: [] });
    gateway.on(`POST /api/sessions/${id}/messages`, { ok: true });
    gateway.on(`POST /api/sessions/${id}/annotate`, { id });
  }
};
const region = async (props: Record<string, unknown>, slots?: Record<string, (p: never) => unknown>) => {
  const m = await mount(ConversationRegion, { composer: COMPOSER, ...props }, slots as never);
  await settle();
  return m;
};
const field = (find: (s: string) => Element | null) => find("textarea[data-test=talk]") as HTMLTextAreaElement;
const write = async (find: (s: string) => Element | null, text: string) => { const f = field(find); f.value = text; f.dispatchEvent(new Event("input")); await nextTick(); };
const submit = async (find: (s: string) => Element | null) => { find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true })); await settle(); };

test("without a send, what is written goes to the session's messages, the draft is emptied and the session is read again", async () => {
  serve();
  const { find } = await region({ session: "s1" });
  const reads = gateway.to("GET /api/sessions/s1").length;
  await write(find, "bonjour");
  await submit(find);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages")[0]!.body, { text: "bonjour", files: [] });
  assert.equal(field(find).value, "");
  assert.equal(gateway.to("GET /api/sessions/s1").length, reads + 1);
});

test("with a send, the owner's route is asked with the text and the files, no message is posted, and the session is read again", async () => {
  serve();
  const told: [string, File[]][] = [];
  const { find } = await region({ session: "s1", send: async (text: string, files: File[]) => { told.push([text, files]); } });
  const reads = gateway.to("GET /api/sessions/s1").length;
  await write(find, "pour le steward");
  await submit(find);
  assert.deepEqual(told, [["pour le steward", []]]);
  assert.equal(gateway.to("POST /api/sessions/s1/messages").length, 0);
  assert.equal(gateway.to("GET /api/sessions/s1").length, reads + 1);
});

test("a refusal keeps the draft and says the failure", async () => {
  serve();
  gateway.on("POST /api/sessions/s1/messages", () => { throw gateway.failure(409, "session archivée"); });
  const { find } = await region({ session: "s1" });
  await write(find, "encore");
  await submit(find);
  assert.equal(field(find).value, "encore");
  assert.match(find("form[data-test=composer]")!.textContent ?? "", /session archivée/);
});

test("a session not yet born reads nothing, offers the field and sends through the owner", async () => {
  serve();
  const told: string[] = [];
  const { find } = await region({ session: "", send: async (text: string) => { told.push(text); } });
  assert.deepEqual(gateway.calls.filter((c) => c.path.startsWith("/api/sessions")), []);
  assert.ok(find("[data-test=talk-start]"));
  await write(find, "premier mot");
  await submit(find);
  assert.deepEqual(told, ["premier mot"]);
});

test("the draft of a session survives a passage through another", async () => {
  serve();
  const { find, set } = await region({ session: "s1" });
  await write(find, "brouillon A");
  await set({ session: "s2" });
  await settle();
  assert.equal(field(find).value, "");
  await set({ session: "s1" });
  await settle();
  assert.equal(field(find).value, "brouillon A");
});

test("retitling posts the annotation, reads again and tells the owner", async () => {
  serve();
  const { find, emitted } = await region({ session: "s1" }, { head: (p: { retitle: (t: string) => unknown }) => h("button", { "data-test": "rename", onClick: () => p.retitle("Mon titre") }) });
  (find("[data-test=rename]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/sessions/s1/annotate")[0]!.body, { title: "Mon titre" });
  assert.deepEqual(emitted.retitled, [[]]);
});

test("it tells the owner whether a draft is being written, for the session shown", async () => {
  serve();
  const { find, emitted, set } = await region({ session: "s1" });
  await write(find, "un début");
  assert.deepEqual(emitted.draft?.at(-1), [true]);
  await set({ session: "s2" });
  await settle();
  assert.deepEqual(emitted.draft?.at(-1), [false]);
  await submit(find);
  await set({ session: "s1" });
  await settle();
  assert.deepEqual(emitted.draft?.at(-1), [true], "the first session's draft is still there");
});

test("a region that goes away says it no longer shows a draft, so the owner's tab does not keep saying there is one", async () => {
  serve();
  const { find, emitted, unmount } = await region({ session: "s1" });
  await write(find, "un début");
  unmount();
  assert.deepEqual(emitted.draft?.at(-1), [false]);
});

test("the draft survives the region: a panel closed and opened again on the same session finds the text", async () => {
  serve();
  const first = await region({ session: "s1" });
  await write(first.find, "à moitié écrit");
  first.unmount();
  const second = await region({ session: "s1" });
  assert.equal(field(second.find).value, "à moitié écrit");
  const other = await region({ session: "s2" });
  assert.equal(field(other.find).value, "", "another session's field does not get it");
});

test("a sent message empties the draft for good: the region mounted again finds nothing", async () => {
  serve();
  const first = await region({ session: "s1" });
  await write(first.find, "parti");
  await submit(first.find);
  first.unmount();
  const second = await region({ session: "s1" });
  assert.equal(field(second.find).value, "");
});

test("the owner's footer is drawn above the field, in the thread and while nothing is read", async () => {
  serve();
  const footer = () => h("p", { "data-test": "owner-footer" }, "à propos de");
  const thread = await region({ session: "s1" }, { footer });
  assert.ok(thread.find("[data-test=owner-footer]"));
  const start = await region({ session: "" }, { footer });
  assert.ok(start.find("[data-test=talk-start] [data-test=owner-footer]"));
});

test("the composer's prefill starts an empty draft and never replaces what is written", async () => {
  serve();
  const { find, set } = await region({ session: "s1", composer: { ...COMPOSER, prefill: "Ajoute une garde." } });
  assert.equal(field(find).value, "Ajoute une garde.");
  await write(find, "mon propre mot");
  await set({ composer: { ...COMPOSER, prefill: "Autre départ." } });
  assert.equal(field(find).value, "mon propre mot");
});

test("a prefill left as it was is replaced by the next, closed and opened again too; once written over it is kept", async () => {
  serve();
  const first = await region({ session: "s1", composer: { ...COMPOSER, prefill: "Étape 1 : " } });
  await first.set({ composer: { ...COMPOSER, prefill: "Étape 2 : " } });
  assert.equal(field(first.find).value, "Étape 2 : ", "the field opened, the next prefill");
  first.unmount();
  const again = await region({ session: "s1", composer: { ...COMPOSER, prefill: "Étape 3 : " } });
  assert.equal(field(again.find).value, "Étape 3 : ", "mounted again, the draft still held the last prefill");
  await write(again.find, "Étape 3 : Pourquoi ?");
  await again.set({ composer: { ...COMPOSER, prefill: "Étape 4 : " } });
  assert.equal(field(again.find).value, "Étape 3 : Pourquoi ?");
});

test("without a composer, the field is the session's own: its message, and a help that says whether a run goes", async () => {
  serve();
  gateway.on("GET /api/sessions/s1", { ...detail("s1"), session: { ...detail("s1").session, status: "running" } });
  const live = await region({ session: "s1", composer: undefined });
  assert.ok(live.find("textarea[data-test=message]"));
  const idle = await region({ session: "s2", composer: undefined });
  assert.notEqual(live.find("textarea")!.getAttribute("placeholder"), idle.find("textarea")!.getAttribute("placeholder"));
  const start = await region({ session: "", composer: undefined });
  assert.ok(start.find("textarea[data-test=message]"), "while nothing is read, too");
});

test("without a composer, what is written goes to the session's messages and the draft survives the region", async () => {
  serve();
  const first = await region({ session: "s1", composer: undefined });
  const own = (find: (s: string) => Element | null) => find("textarea[data-test=message]") as HTMLTextAreaElement;
  own(first.find).value = "mot";
  own(first.find).dispatchEvent(new Event("input"));
  await nextTick();
  first.unmount();
  const second = await region({ session: "s1", composer: undefined });
  assert.equal(own(second.find).value, "mot");
  await submit(second.find);
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages")[0]!.body, { text: "mot", files: [] });
});

test("the field keeps the focus when the read answers and the thread replaces the start", async () => {
  serve();
  let answer!: (v: unknown) => void;
  gateway.on("GET /api/sessions/s1", () => new Promise((r) => { answer = r; }));
  const m = await mount(ConversationRegion, { session: "s1", composer: undefined });
  await nextTick();
  const before = m.find("textarea[data-test=message]") as HTMLTextAreaElement;
  before.focus();
  answer(detail("s1"));
  await settle();
  const after = m.find("textarea[data-test=message]");
  assert.notEqual(after, before, "the thread drew its own field");
  assert.ok(document.activeElement === after, "and it has the focus");
});

test("the slot tail gets the last run read, in the thread", async () => {
  serve();
  gateway.on("GET /api/sessions/s1", { ...detail("s1"), runs: [{ id: 1, started_at: "2026-11-09T10:00:00Z", ended_at: "2026-11-09T10:01:00Z", result: "ok", cost_usd: 0.1, models: [], input_tokens: 10, output_tokens: 5 }] });
  const seen: unknown[] = [];
  const { find } = await region({ session: "s1" }, { tail: (p: { last: { start?: string } | null }) => { seen.push(p.last); return h("p", { "data-test": "owner-tail" }, "queue"); } });
  assert.ok(find("[data-test=chat] [data-test=owner-tail]"));
  assert.ok(seen.some((l) => l !== null), "a last run, once read");
});

test("the slot field replaces the field in the thread and at the start, and nothing is posted by the region", async () => {
  serve();
  const field = () => h("textarea", { "data-test": "owner-field" });
  const thread = await region({ session: "s1" }, { field });
  assert.ok(thread.find("[data-test=owner-field]"));
  assert.equal(thread.find("textarea[data-test=talk]"), null);
  const start = await region({ session: "" }, { field });
  assert.ok(start.find("[data-test=talk-start] [data-test=owner-field]"));
  assert.equal(gateway.to("POST /api/sessions/s1/messages").length, 0);
});

test("a change of `moved` reads the session again; the same `moved` does not", async () => {
  serve();
  const { set } = await region({ session: "s1", moved: "a" });
  const reads = () => gateway.to("GET /api/sessions/s1").length;
  const first = reads();
  await set({ moved: "a" });
  await settle();
  assert.equal(reads(), first, "the same mark, no read");
  await set({ moved: "b" });
  await settle();
  assert.equal(reads(), first + 1);
});

test("the region exposes follow, which is the thread's", async () => {
  serve();
  let exposed: { follow?: unknown } | undefined;
  const Host = defineComponent({ setup() { const r = ref<{ follow?: unknown } | null>(null); onMounted(() => { exposed = r.value ?? undefined; }); return () => h(ConversationRegion, { ref: r, session: "s1", composer: COMPOSER } as never); } });
  await mount(Host);
  await settle();
  assert.equal(typeof exposed?.follow, "function");
});

test("a conversation not yet born keeps its draft for its owner alone: two owners do not share the empty id", async () => {
  serve();
  const a = await region({ session: "", owner: "agent:ravel" });
  await write(a.find, "pour Ravel");
  const b = await region({ session: "", owner: "steward:instance" });
  assert.equal(field(b.find).value, "", "another owner's field is empty");
  a.unmount();
  const again = await region({ session: "", owner: "agent:ravel" });
  assert.equal(field(again.find).value, "pour Ravel", "the owner finds it when its panel opens again");
});

test("without an owner, a conversation not yet born shares its draft with no other region", async () => {
  serve();
  const a = await region({ session: "" });
  await write(a.find, "seul");
  const b = await region({ session: "" });
  assert.equal(field(b.find).value, "");
});

test("a run that ended before the conversation was first read still has its trace read, as the recruits' and the steward's panels need", async () => {
  serve();
  gateway.on("GET /api/sessions/s1", { ...detail("s1"), runs: [{ id: 1, started_at: "2026-11-09T10:00:00Z", ended_at: "2026-11-09T10:01:00Z", result: "ok", cost_usd: 0.1, models: [], input_tokens: 1, output_tokens: 1 }] });
  await region({ session: "s1" });
  await settle();
  assert.ok(gateway.to("GET /api/sessions/s1/trace").length >= 2, "the trace was read before the run's end only, and never again");
});

test("it tells the owner whether the session read is archived, and that it is not any more when it goes away", async () => {
  serve();
  gateway.on("GET /api/sessions/s1", { ...detail("s1"), session: { ...detail("s1").session, archived: true } });
  const { emitted, unmount } = await region({ session: "s1" });
  assert.deepEqual(emitted.archived?.at(-1), [true]);
  unmount();
  assert.deepEqual(emitted.archived?.at(-1), [false]);
});

const CONTENT = Array.from({ length: 120 }, (_, i) => `line ${i} of the file written`).join("\n");
const OUTPUT = "o".repeat(7412);
const SAY = Array.from({ length: 40 }, (_, i) => `Sentence number ${i} of a long say.`).join("\n\n");
const light = { say: "", say_size: 0, say_cut: false };
const serveRun = () => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "talk-s1", status: "done", owner: "director" }, runs: [{ id: "r1", n: 1, status: "done", started_at: "2026-01-01T00:00:00Z", ended_at: "2026-01-01T00:01:00Z", cost_usd: 0, models: [], turns: 1 }], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [{ n: 1, id: "r1", steps: [
    { ...light, say: SAY.slice(0, 2000), say_size: SAY.length, say_cut: true, tool: null },
    { ...light, tool: { name: "Write", arg: "/w/a.py", output: OUTPUT.slice(0, 2000), ok: true, input_size: CONTENT.length + 40, input_cut: true, output_size: OUTPUT.length, output_cut: true } },
  ] }] });
  gateway.on("GET /api/sessions/s1/verbatim", (call: { query?: Record<string, unknown> }) => {
    const step = call.query?.step;
    return { session: "s1", runs: [{ n: 1, id: "r1", read: true, told: [], result: "", steps: [step === 0
      ? { i: 0, say: SAY, tool: null }
      : { i: 1, say: "", tool: { name: "Write", input: { file_path: "/w/a.py", content: CONTENT }, output: OUTPUT, ok: true, at: "" } }] }] };
  });
};
const unfoldWork = async (find: (s: string) => Element | null) => { (find(".work__line") as HTMLElement).click(); await settle(); };

test("341:C1 a cut call, clicked, reads its step by run and place, and draws the input it was served, whole", async () => {
  serveRun();
  const { find, findAll } = await region({ session: "s1" });
  await unfoldWork(find);
  assert.equal(gateway.to("GET /api/sessions/s1/verbatim").length, 0, "nothing is read before a click");
  (find(".call__line") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("GET /api/sessions/s1/verbatim").map((c) => c.query), [{ run: 1, step: 1 }]);
  assert.equal(find("[data-test=input-block] pre")?.textContent, CONTENT);
  assert.equal(findAll("[data-test=copy]").length, 2);
});

test("341:C2 the output of 7 412 characters and the say of 3 100 are drawn whole, the marks gone", async () => {
  serveRun();
  const { find, findAll } = await region({ session: "s1" });
  await unfoldWork(find);
  (find(".call__line") as HTMLElement).click();
  (find("[data-test=say-more]") as HTMLElement).click();
  await settle();
  assert.equal(find("[data-test=output-block] pre")?.textContent?.length, 7412);
  assert.match(find(".say__text")?.textContent ?? "", /Sentence number 39 of a long say\./);
  assert.equal(findAll(".work__steps .cut").length, 0);
  assert.equal(gateway.to("GET /api/sessions/s1/verbatim").length, 2);
});

test("a Hub that does not answer says so, Réessayer reads the step again", async () => {
  serveRun();
  const { find } = await region({ session: "s1" });
  await unfoldWork(find);
  gateway.on("GET /api/sessions/s1/verbatim", () => { throw gateway.failure(503, "hub muet"); });
  (find(".call__line") as HTMLElement).click();
  await settle();
  assert.ok(find("[data-test=read-down]"));
  serveRun();
  (find("[data-test=retry]") as HTMLElement).click();
  await settle();
  assert.equal(find("[data-test=read-down]"), null);
  assert.equal(find("[data-test=input-block] pre")?.textContent, CONTENT);
});

test("the slots lead, during and beneath put what the owner knows at the head of the thread, before the answer of a run and under what it said", async () => {
  serve();
  gateway.on("GET /api/sessions/s1", {
    ...detail("s1"),
    runs: [{ id: "r1", n: 1, status: "done", started_at: "2026-11-09T10:00:00Z", ended_at: "2026-11-09T10:01:00Z", result: "ok", cost_usd: 0.1, models: [] }],
    messages: [{ id: 7, at: "2026-11-09T09:59:00Z", sender: "director", sender_name: "Directeur", body: "Vas-y.", text: "Vas-y.", state: "delivered", run: "r1", files: [] }],
  });
  const slot = (name: string) => (p: { run?: number; message?: number }) => h("i", { "data-test": `owner-${name}` }, `${name}:${p.run ?? ""}:${p.message ?? ""}`);
  const { findAll } = await region({ session: "s1" }, { lead: slot("lead"), during: slot("during"), beneath: slot("beneath") } as never);
  assert.deepEqual(findAll("[data-test=chat] [data-test^=owner-]").map((e) => e.textContent), ["lead::", "beneath:1:7", "during:1:", "beneath:1:"]);
});

test("637 an `autofocus` composer asks the field to take the focus, without session and with one; the others do not", async () => {
  serve();
  for (const session of ["", "s1"]) {
    const on = await region({ session, composer: { ...COMPOSER, autofocus: true } });
    assert.equal(field(on.find).hasAttribute("autofocus"), true);
    on.unmount();
    const off = await region({ session });
    assert.equal(field(off.find).hasAttribute("autofocus"), false);
    off.unmount();
  }
});

test("631:C13 a conversation that cannot be read says it in place of the messages: nothing says it is being read, nor that there is none", async () => {
  serve();
  gateway.on("GET /api/sessions/s1", () => { throw gateway.failure(500, "boum"); });
  const { find } = await region({ session: "s1" }, { empty: () => h("p", { "data-test": "nothing-yet" }), unread: () => h("p", { "data-test": "kept" }) });
  assert.ok(find("[data-test=thread-failed]"));
  assert.equal(find("[data-test=nothing-yet]"), null);
  assert.ok(find("[data-test=kept]"), "what a caller keeps under the failure");
});
