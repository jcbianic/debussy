import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { ChatRun } from "../../utils/chat.ts";
import { stubClipboard } from "../../../../../test/clipboard.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Run from "./Run.vue";

const asked = { id: 1, at: "2026-11-08T14:29:00Z", sender: "director", sender_name: "director", body: "Vas-y.", state: "delivered" as const, run: "r2", files: [], preamble: "", text: "Vas-y.", report: null };
const run = (more: Partial<ChatRun> = {}): ChatRun => ({
  n: 2, id: "r2", applied: true, status: "done", live: false, failed: false, start: "2026-11-08T14:29:00Z", end: "2026-11-08T14:31:00Z", cost: 0.64, models: [], debussy: "0.2.0-nightly.3@acf5069", turns: 14,
  asked: [asked], steps: [{ say: "je lis", say_size: 6, say_cut: false, tool: null }], result: "C'est **fait**.", ...more,
});
const now = Date.parse("2026-11-08T15:00:00Z");

test("a run says its number, how long, its turns and its cost, and marks what it was asked read by it", async () => {
  const { find } = await mount(Run, { session: "s", run: run(), now });
  assert.match(find(".chat__label")?.textContent ?? "", /run 2.*2 min.*14 tours.*0,64\u00a0\$US/);
  assert.equal(find("[data-run]")?.getAttribute("data-run"), "2");
  assert.equal(find(".chat__said [data-test=bubble]")?.textContent, "Vas-y.");
  assert.match(find(".chat__seen")?.textContent ?? "", /Directeur · 08\/11 15:29 · lu par ce run/);
});

test("a run says its cost once: what each model cost of it, and one it did not name, are the title of that cost (UX 48)", async () => {
  const models = [
    { model: "claude-opus-5-5", family: "opus", cost_usd: 0.5, input_tokens: 9, output_tokens: 4, estimated: false },
    { model: "sonnet", family: "sonnet", cost_usd: 0.14, input_tokens: 0, output_tokens: 0, estimated: true },
  ];
  const { find } = await mount(Run, { session: "s", run: run({ models }), now });
  const said = find(".chat__label")?.textContent ?? "";
  assert.equal(said.match(/\$US/g)?.length, 1);
  assert.doesNotMatch(said, /opus|sonnet/);
  assert.equal(find("[data-test=run-cost]")?.getAttribute("title"), "claude-opus-5-5 · 0,50\u00a0$US\nsonnet · 0,14\u00a0$US (modèle demandé : le run n'a pas dit lequel l'a servi)");
});

test("the agent's answer is drawn as markdown in its bubble, what it did folded beside its name", async () => {
  const { find } = await mount(Run, { session: "s", run: run(), now });
  assert.equal(find("[data-side=in] .md strong")?.textContent, "fait");
  assert.match(find(".persona__head [data-test=work]")?.textContent ?? "", /Travail.*1 remarque/);
});

test("a failed run tints its line and its bubble; a live one types until it answers", async () => {
  const failed = await mount(Run, { session: "s", run: run({ status: "failed", failed: true }), now });
  assert.equal(failed.find(".chat__run")?.getAttribute("data-state"), "bad");
  assert.equal(failed.find("[data-side=in]")?.getAttribute("data-tone"), "bad");
  const live = await mount(Run, { session: "s", run: run({ status: "running", live: true, end: null, cost: null, result: "" }), now });
  assert.equal(live.find(".chat__run")?.getAttribute("data-state"), "live");
  assert.ok(live.find(".bubble__typing"));
});

test("a live run read again with more steps keeps the same dots element, so the animation never restarts", async () => {
  const live = run({ status: "running", live: true, end: null, cost: null, result: "" });
  const { find, set } = await mount(Run, { session: "s", run: live, now });
  const dots = find(".bubble__typing");
  await set({ run: { ...live, steps: [{ say: "je lis", say_size: 6, say_cut: false, tool: null }] } });
  assert.equal(find(".bubble__typing"), dots);
});

test("a run ended without an answer says its status", async () => {
  const { find } = await mount(Run, { session: "s", run: run({ status: "lost", failed: true, result: "" }), now });
  assert.equal(find(".chat__none")?.textContent, "perdue");
});

const ravel = { id: "lead", name: "Ravel", has_face: true };

test("the agent is its persona: its face, its name and function, the time its run ended and its work, above its bubble", async () => {
  const { find } = await mount(Run, { session: "s", run: run(), persona: ravel, now });
  assert.equal(find(".chat__agent img.persona__face")?.getAttribute("src"), "/api/agents/lead/face");
  assert.match(find(".chat__agent .persona__head")?.textContent ?? "", /Ravel.*15:31.*Travail/);
  assert.equal(find(".persona__body [data-side=in] .md strong")?.textContent, "fait");
});

test("a run still going has no time yet; with no persona the provider speaks", async () => {
  const live = await mount(Run, { session: "s", run: run({ status: "running", live: true, end: null, cost: null, result: "" }), persona: ravel, now });
  assert.doesNotMatch(live.find(".chat__agent .persona__head")?.textContent ?? "", /\d\d:\d\d/);
  const none = await mount(Run, { session: "s", run: run(), now });
  assert.match(none.find(".chat__agent .persona__head")?.textContent ?? "", /^\s*Claude/);
  assert.equal(none.find(".chat__agent img")?.getAttribute("src"), "/providers/claude.svg");
});

test("what was asked is drawn by its sender: the Director to the right by their name and image, an agent to the left in a third bubble", async () => {
  const lead = { id: "lead", name: "Ravel", has_face: true };
  const said = { ...asked, id: 2, sender: "s9", sender_name: "alpha", body: "Passe-moi le brief." };
  const who = { director: { key: "director", name: "jc", avatar: "jc-1" }, agents: { s9: lead } };
  const { find, findAll } = await mount(Run, { session: "s", run: run({ asked: [asked, said] }), now, who });
  const [mine, theirs] = findAll(".chat__said");
  assert.equal(mine?.getAttribute("data-side"), "right");
  assert.match(mine?.querySelector(".persona__head")?.textContent ?? "", /jc/);
  assert.equal(mine?.querySelector("img")?.getAttribute("src"), "/api/director/avatar?v=jc-1");
  assert.equal(mine?.querySelector("[data-test=bubble]")?.getAttribute("data-side"), "out");
  assert.equal(theirs?.getAttribute("data-side"), "left");
  assert.match(theirs?.querySelector(".persona__head")?.textContent ?? "", /Ravel/);
  assert.equal(theirs?.querySelector("[data-test=bubble]")?.getAttribute("data-side"), "other");
  assert.match(theirs?.querySelector(".chat__seen")?.textContent ?? "", /alpha · .* · lu par ce run/);
  assert.equal(find("[data-side=in]")?.getAttribute("data-side"), "in");
});

test("the engine speaks as « Moteur », at the left", async () => {
  const engine = { ...asked, sender: "engine:sweep", sender_name: "engine:sweep" };
  const { find } = await mount(Run, { session: "s", run: run({ asked: [engine] }), now });
  assert.match(find(".chat__said .persona__head")?.textContent ?? "", /Moteur/);
  assert.equal(find(".chat__said")?.getAttribute("data-side"), "left");
});

test("what its start put before the text is folded above the bubble, on its side, and the bubble holds the text alone", async () => {
  const told = { ...asked, body: "Tu relis.\n\n---\n\nVas-y.", preamble: "Tu relis.\nEt tu dis.", text: "Vas-y." };
  const { find } = await mount(Run, { session: "s", run: run({ asked: [told] }), now });
  const fold = find(".chat__said .persona__body > details[data-test=preamble]");
  assert.match(fold?.querySelector("summary")?.textContent ?? "", /Brief · 2 lignes/);
  assert.equal(fold?.hasAttribute("open"), false);
  assert.equal(fold?.querySelector(".chat__preamble-text")?.textContent, "Tu relis.\nEt tu dis.");
  assert.equal(find(".chat__said [data-test=bubble]")?.textContent, "Vas-y.");
});

test("a message reduced to its brief draws the fold and no empty bubble", async () => {
  const told = { ...asked, body: "Tu relis.", preamble: "Tu relis.", text: "", files: [] };
  const { find } = await mount(Run, { session: "s", run: run({ asked: [told] }), now });
  assert.ok(find(".chat__said details[data-test=preamble]"));
  assert.equal(find(".chat__said [data-test=bubble]"), null);
});

test("a message with no preamble draws no fold", async () => {
  const { find } = await mount(Run, { session: "s", run: run(), now });
  assert.equal(find("[data-test=preamble]"), null);
});

test("what the run was asked and the agent's answer each have a button that copies the source text", async () => {
  const { find, findAll } = await mount(Run, { session: "s", run: run(), now });
  assert.equal(findAll("[data-test=bubble-copy]").length, 2);
  assert.deepEqual(await stubClipboard(() => (find(".chat__said [data-test=bubble-copy]") as HTMLElement).click()), ["Vas-y."]);
  assert.deepEqual(await stubClipboard(() => (find("[data-side=in] [data-test=bubble-copy]") as HTMLElement).click()), ["C'est **fait**."]);
});

test("an answer with no text yet has no copy button", async () => {
  const { find } = await mount(Run, { session: "s", run: run({ result: "", live: true }), now });
  assert.equal(find("[data-side=in] [data-test=bubble-copy]"), null);
  assert.ok(find(".chat__said [data-test=bubble-copy]"));
});

test("the copy button of a message with a preamble copies what was written, not the instructions", async () => {
  const told = { ...asked, body: "Tu relis.\n\n---\n\nVas-y.", preamble: "Tu relis.", text: "Vas-y." };
  const { find } = await mount(Run, { session: "s", run: run({ asked: [told] }), now });
  assert.deepEqual(await stubClipboard(() => (find(".chat__said [data-test=bubble-copy]") as HTMLElement).click()), ["Vas-y."]);
});

test("the Debussy that launched a run is the title of its number, never written in clear, « inconnu » for a run of before it was kept (UX 48)", async () => {
  const known = await mount(Run, { session: "s", run: run(), now });
  assert.equal(known.find("[data-test=run-n]")?.getAttribute("title"), "Lancé par Debussy 0.2.0-nightly.3@acf5069");
  assert.doesNotMatch(known.find(".chat__label")?.textContent ?? "", /nightly/);
  const old = await mount(Run, { session: "s", run: run({ debussy: "" }), now });
  assert.equal(old.find("[data-test=run-n]")?.getAttribute("title"), "Lancé par Debussy inconnu");
});

const body = "La délégation menu-accessible (sh4b0a) a fini son run 1 : done.\n\nLe menu se lit au **clavier**.\n\nTout ce qu'elle a fait : `debussy session show --name menu-accessible`.";
const report = { id: "s9", name: "menu-accessible", label: "Menu accessible : focus et évitement", archived: false, n: 1, status: "done" as const, result: "Le menu se lit au **clavier**." };
const told = { ...asked, sender: "s9", sender_name: "Vivaldi · pour Bach", body, text: body, report };
const vivaldi = { director: null, agents: { s9: { id: "sh4b0a", name: "Vivaldi", has_face: false } } };

test("the report of a delegation says who ended and how, leads to its session and folds the rest: no emitted id, no command (UX 48)", async () => {
  const { find } = await mount(Run, { session: "s", run: run({ asked: [told] }), now, who: vivaldi });
  assert.equal(find("[data-test=report] > b")?.textContent, "Vivaldi a fini · terminée");
  const link = find("[data-test=report] a");
  assert.deepEqual([link?.textContent, link?.getAttribute("href")], ["Menu accessible : focus et évitement", "/observability/sessions/s9"]);
  const rest = find("[data-test=report-rest]");
  assert.equal(rest?.hasAttribute("open"), false);
  assert.equal(rest?.querySelector("strong")?.textContent, "clavier");
  assert.doesNotMatch(find(".chat__said")?.textContent ?? "", /sh4b0a|debussy session|: done/);
});

test("the report says it in the reader's language, how it failed too, and with no result folds nothing (UX 48)", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Run, { session: "s", run: run({ asked: [{ ...told, report: { ...report, status: "failed", result: "" } }] }), now, who: vivaldi });
    assert.equal(find("[data-test=report] > b")?.textContent, "Vivaldi ended · failed");
    assert.equal(find("[data-test=report-rest]"), null);
  });
});

test("the mark « donné, pas appliqué » is on a run whose text was not applied, and only there: not on true, not on null", async () => {
  const unapplied = await mount(Run, { session: "s", run: run({ applied: false }), now });
  const mark = unapplied.find("[data-test=run-unapplied]");
  assert.equal(mark?.textContent?.trim(), "donné, pas appliqué");
  assert.equal(mark?.getAttribute("title"), "Run repris : un autre texte a été donné, la session garde celui de sa naissance. Il prendra effet à la prochaine relève.");
  for (const applied of [true, null]) assert.equal((await mount(Run, { session: "s", run: run({ applied }), now })).find("[data-test=run-unapplied]"), null);
});

test("a click on the mark says so, for the conversation to open the text in force on its Instructions tab", async () => {
  const { find, emitted } = await mount(Run, { session: "s", run: run({ applied: false }), now });
  (find("[data-test=run-unapplied]") as HTMLButtonElement).click();
  assert.equal(emitted["in-force"]?.length, 1);
});

test("the `beneath` of a message sits in the run, after the bubble of the message, never inside it, so that it can take the width of the thread", async () => {
  const [{ h }] = [await import("vue")];
  const { find } = await mount(Run, { session: "s", run: run(), now }, { beneath: (p: { message?: number }) => (p.message == null ? undefined : h("i", { "data-test": "beneath" }, "b")) } as never);
  const beneath = find("[data-test=beneath]");
  assert.equal(beneath?.parentElement?.classList.contains("chat__run"), true);
  assert.equal(beneath?.closest(".chat__said"), null);
});

test("a run opens `beneath` under each message that has a place, then `during` before the reply, then `beneath` under the reply, what a page knows of the thread going there", async () => {
  const [{ h }] = [await import("vue")];
  const seen: string[] = [];
  const { findAll } = await mount(Run, { session: "s", run: run({ asked: [asked, { ...asked, id: null, text: "En file." }] }), now }, {
    beneath: (p: { run: number; message?: number }) => { seen.push(`beneath ${p.run} ${p.message ?? "-"}`); return h("i", { "data-test": "beneath" }, `b${p.message ?? "reply"}`); },
    during: (p: { run: number }) => { seen.push(`during ${p.run}`); return h("i", { "data-test": "during" }, "d"); },
  } as never);
  assert.deepEqual(seen, ["beneath 2 1", "during 2", "beneath 2 -"]);
  const order = findAll(".chat__run [data-test=beneath], .chat__run [data-test=during], .chat__run [data-test=bubble]").map((e) => e.textContent);
  assert.deepEqual(order, ["Vas-y.", "b1", "En file.", "d", "C'est fait.", "breply"]);
});
