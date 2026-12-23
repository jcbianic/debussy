import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { detail, DEMO, FRAMING, PR, QUESTIONS } from "../../../test/fixtures.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Course from "./Course.vue";

const step = (state: string, status: string, label = state, more = {}) => ({ state, label, status, visits: [], seconds: 0, ...more });
const framing = { decision: "framing", label: "Verdict de cadrage", status: "taken", option: "go", option_label: "Go", green: true, before: "build", opens: "build", pieces: [{ type: "framing", role: "judged" }, { type: "questions", role: "answer" }] };
const validation = { decision: "validation", label: "Validation", status: "awaited", option: "", option_label: "", green: false, before: "landing", opens: "validation", pieces: [{ type: "demo", role: "judged" }] };
const COURSE = [
  { stage: "framing", label: "Cadrage", status: "visited", seconds: 0, result: false, decisions: [], pieces: [], steps: [step("framing", "visited")] },
  { stage: "build", label: "Construction", status: "visited", seconds: 0, result: false, decisions: [framing], pieces: [], steps: [step("build", "visited")] },
  { stage: "validation", label: "À valider", status: "current", seconds: 0, result: true, decisions: [validation], pieces: [{ type: "pr", role: "entry" }], steps: [step("validation", "visited", "À valider"), step("landing", "current", "Atterrissage")] },
] as unknown as CardDetail["course"];
const PROPS = (more = {}) => ({ detail: detail({ course: COURSE, outcome: "", ...more }) });
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("523:C2 a stage says its name and duration on its first line, its sub-state and ×n on the second; ×n is said in words", async () => {
  const again = { visits: [{ entered: "a", left: "b" }, { entered: "c", left: "d" }] };
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, seconds: 25_500, steps: [step("plan", "visited"), step("implement", "visited", "impl.", again), step("review", "visited")] } : g.result ? { ...g, seconds: 600 } : g)) as unknown as CardDetail["course"];
  const { find } = await mount(Course, PROPS({ course }));
  const build = find("[data-test=card-stage-build]")!;
  assert.equal(text(build.querySelector(".card-stage__first")), "Construction 7 h 05 min");
  assert.match(text(build.querySelector(".card-stage__second")), /^passée · impl\. ×2/);
  assert.equal(text(build.querySelector(".card-stage__again")), "impl. ×2");
  assert.equal(text(build.querySelector(".sr-only")), "impl. visitée 2 fois", "said in words for a reader");
  assert.equal(build.querySelector(".card-stage__again")!.getAttribute("aria-hidden"), "true");
  assert.equal(text(find("[data-test=card-stage-validation] .card-stage__second")), "en cours · Atterrissage");
  assert.equal(text(find("[data-test=card-stage-validation] .card-stage__first")), "À valider 10 min");
  assert.equal(text(find("[data-test=card-stage-framing] .card-stage__first")), "Cadrage", "no time, none said");
  assert.equal(find("[data-test=card-stage-framing] .card-stage__again"), null);
});

test("523:C3 a decision: tinted and « attend votre décision » when awaited, a tick and its option once taken, dotted and « à venir » to come", async () => {
  const { find } = await mount(Course, PROPS());
  const row = (id: string) => find(`[data-test=card-frieze-${id}]`)!;
  assert.equal(row("validation").getAttribute("data-status"), "awaited");
  assert.match(row("validation").textContent!, /attend votre décision/);
  assert.equal(row("framing").getAttribute("data-status"), "taken");
  assert.match(row("framing").textContent!, /Verdict de cadrage.*Go/);
  assert.ok(row("framing").querySelector("[data-test=card-frieze-tick]"), "a tick");
  const ahead = await mount(Course, PROPS({ course: COURSE.map((g) => ({ ...g, status: "never", decisions: g.decisions.map((x) => ({ ...x, status: "upcoming", option: "", option_label: "" })) })) }));
  assert.equal(ahead.find("[data-test=card-frieze-validation]")!.textContent, "Validationà venir");
  assert.equal(ahead.find("[data-test=card-frieze-validation]")!.hasAttribute("data-future"), true);
  assert.equal(ahead.find("[data-test=card-stage-build]")!.hasAttribute("data-future"), true);
  assert.equal(ahead.find("[data-test=card-stage-build] .card-stage__second")!.textContent, "jamais atteinte");
});

test("544:C5 a decision asked and not receivable is dotted and says « non recevable », apart from one awaited", async () => {
  const { find } = await mount(Course, PROPS({ course: COURSE.map((g) => ({ ...g, decisions: g.decisions.map((x) => (x.decision === "validation" ? { ...x, status: "held" } : x)) })) as unknown as CardDetail["course"] }));
  const row = find("[data-test=card-frieze-validation]")!;
  assert.equal(row.getAttribute("data-status"), "held");
  assert.match(row.textContent!, /non recevable/);
  assert.equal(row.hasAttribute("data-future"), true);
});

test("523:C7 a finished card says its end on its last stage, never « en cours »", async () => {
  const course = COURSE.map((g) => (g.result ? { ...g, seconds: 250_000, steps: [step("validation", "visited"), step("landing", "current", "Atterrissage", { seconds: 248_000 })] } : g)) as unknown as CardDetail["course"];
  const done = await mount(Course, PROPS({ course, outcome: "success" }));
  assert.equal(text(done.find("[data-test=card-stage-validation] .card-stage__second")), "finie, réussie · Atterrissage");
  assert.equal(text(done.find("[data-test=card-stage-validation] .card-stage__first")), "À valider 33 min", "the time stops at the end");
  assert.equal(done.find("[data-test=card-stage-validation]")!.getAttribute("data-ended"), "success");
  assert.doesNotMatch(done.find("[data-test=card-course]")!.textContent!, /en cours/);
  const failed = await mount(Course, PROPS({ course, outcome: "failure" }));
  assert.match(text(failed.find("[data-test=card-stage-validation] .card-stage__second")), /^finie, échouée/);
  const going = await mount(Course, PROPS({ course }));
  assert.match(text(going.find("[data-test=card-stage-validation] .card-stage__second")), /^en cours/);
});

const key = (k: string) => { const e = new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true }); document.activeElement!.dispatchEvent(e); return e; };
const stageButton = (find: (s: string) => Element | null, stage: string) => find(`[data-test=card-stage-${stage}]`) as HTMLElement;

const plan = { ...PR, type: "plan", label: "Le plan", form: "file", count: 0, versions: [], awaited: false };
const WISHES = (more = {}) => {
  const course = COURSE.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }, { type: "architecture", role: "free" }, { type: "report", role: "free" }] } : g)) as unknown as CardDetail["course"];
  const artifacts = [{ id: "architecture", label: "L'architecture (diagramme)", form: "file" }, { id: "report", label: "Le rapport", form: "link" }];
  const ask_steps = [{ state: "validation", label: "À valider", demandable: ["plan"] }];
  return { detail: detail({ course, outcome: "", groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, PR, plan] }], ask_steps, type: { artifacts } as never, ...more }), tab: "framing", stage: "framing" };
};
const asked = (type: string, required = false) => ({ type, type_label: type, state: required ? "validation" : "", state_label: required ? "À valider" : "", required, deposited: false, missing: true, always: false, description: "" });

test("536:T3 the rail draws under each stage its pieces, then its tray; the stages are pressed buttons, not tabs", async () => {
  const { find, findAll } = await mount(Course, WISHES(), { head: () => "HEAD" });
  const nav = find("[data-test=card-course]")!;
  assert.equal(nav.children[1]!.textContent, "HEAD", "« À vous » follows « Échange »");
  assert.deepEqual(findAll("[data-test=card-course] [data-row]").map((li) => li.getAttribute("data-row")), ["stage:framing", "line:questions", "line:framing", "line:plan", "tray:framing", "decision:framing", "stage:build", "stage:validation", "line:demo", "line:pr", "decision:validation"]);
  assert.equal(nav.querySelectorAll("[role=tab], [role=tablist]").length, 0, "nothing is a tab: a line holds buttons");
  assert.deepEqual(findAll("[data-stage]").map((b) => [b.tagName, b.getAttribute("aria-pressed")]), [["BUTTON", "true"], ["BUTTON", "false"], ["BUTTON", "false"]], "the stage chosen is pressed");
  assert.ok(stageButton(find, "build").querySelector(".card-stage__second"), "the stage keeps its second line (the e2e reads it)");
  assert.equal(findAll("[data-test=card-course] [data-test=card-frieze-tick]").length, 1);
  const none = await mount(Course, { ...WISHES(), detail: detail({ course: [] }) });
  assert.equal(none.findAll("[data-row]").length, 0, "a card on no board has an empty rail");
});

test("536 ↑ ↓ move from stage to stage over the lines; a click chooses (aria-pressed)", async () => {
  const { find, emitted } = await mount(Course, { ...WISHES(), stage: "build" });
  stageButton(find, "build").focus();
  assert.equal(key("ArrowDown").defaultPrevented, true);
  assert.equal(document.activeElement?.getAttribute("data-test"), "card-stage-validation", "over the lines and the diamond between");
  key("ArrowDown");
  assert.equal(document.activeElement?.getAttribute("data-test"), "card-stage-validation", "none after the last");
  key("ArrowUp"); key("ArrowUp"); key("ArrowUp");
  assert.equal(document.activeElement?.getAttribute("data-test"), "card-stage-framing");
  assert.equal(emitted.stage?.length ?? 0, 0, "the focus alone chooses nothing");
  (find("[data-test=card-line-plan]") as HTMLElement).focus();
  assert.equal(key("ArrowDown").defaultPrevented, false, "on a line, the arrows are the page's");
  stageButton(find, "validation").click();
  assert.deepEqual(emitted.stage!.map((a) => a[0]), ["validation"]);
});

test("536 a click on a line opens its piece; the line says its tag and marks the open one", async () => {
  const { find, emitted } = await mount(Course, { ...WISHES(), tab: "plan" });
  (find("[data-test=card-line-framing]") as HTMLElement).click();
  assert.deepEqual(emitted.tab, [["framing"]]);
  assert.equal(find("[data-test=card-line-plan]")!.getAttribute("aria-current"), "true");
  assert.equal(find("[data-test=card-line-framing]")!.hasAttribute("aria-current"), false);
  assert.deepEqual(["framing", "plan"].map((tab) => text(find(`[data-test=card-line-${tab}] .card-line__tag`))), ["", "facultative"], "a verdict taken is an icon");
  assert.equal(find("[data-test=card-line-plan]")!.getAttribute("aria-label"), "Le plan, facultative");
});

test("536:C2 a click on the hand asks a wish for that type, at once; a piece deposited has no hand", async () => {
  const { find, emitted } = await mount(Course, WISHES());
  assert.equal(find("[data-test=card-ask-framing]"), null, "deposited");
  const hand = find("[data-test=card-ask-plan]") as HTMLElement;
  assert.equal(hand.getAttribute("aria-label"), "Demander « Le plan »");
  hand.click();
  assert.deepEqual(emitted.ask, [["plan"]]);
});

test("536 a line asked says « demandée » with the hand's mark; the lock asks to require the piece before its step, then the line says « exigée »", async () => {
  const { find, emitted } = await mount(Course, WISHES({ demands: [asked("plan")] }));
  assert.equal(text(find("[data-test=card-line-plan] .card-line__tag")), "demandée");
  assert.ok(find("[data-test=card-line-plan] .card-tab__ask"), "the mark of the hand");
  assert.equal(find("[data-test=card-ask-plan]"), null, "asked: no hand");
  const lock = find("[data-test=card-require-plan]") as HTMLElement;
  assert.equal(lock.getAttribute("aria-label"), "Exiger « Le plan » avant « À valider »");
  lock.click();
  assert.deepEqual(emitted.require, [["plan", "validation"]]);
  const required = await mount(Course, WISHES({ demands: [asked("plan", true)] }));
  assert.equal(text(required.find("[data-test=card-line-plan] .card-line__tag")), "exigée");
  assert.equal(required.find("[data-test=card-require-plan]"), null, "a demand is not withdrawn: no more gesture");
  assert.equal(required.find("[data-test=card-ask-plan]"), null);
});

test("536 the line asked breathes; a refusal is written under it, and × lets it go", async () => {
  const { find, findAll, emitted, set } = await mount(Course, { ...WISHES({ demands: [asked("plan")] }), asking: { type: "plan", busy: true, failure: "" } });
  const lock = find("[data-test=card-require-plan]")!;
  assert.deepEqual([lock.hasAttribute("data-busy"), lock.getAttribute("aria-disabled")], [true, "true"]);
  (lock as HTMLElement).click();
  assert.equal(emitted.require, undefined, "a gesture awaited is not sent twice");
  await set({ asking: { type: "plan", busy: false, failure: "Le board n'accepte pas « Le plan »." } });
  const refusal = find("[data-row='refusal:plan']")!;
  assert.equal(refusal.getAttribute("role"), "alert");
  assert.match(text(refusal), /Le board n'accepte pas/);
  assert.equal(refusal.previousElementSibling!.getAttribute("data-row"), "line:plan", "under its line");
  (refusal.querySelector("button") as HTMLElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
  assert.equal(findAll("[role=alert]").length, 1);
});

test("536:C3 the tray: ← → move along it, the name of the icon pointed or focused is said beside it, a click asks a wish", async () => {
  const { find, findAll, emitted, set } = await mount(Course, WISHES());
  const tray = find("[data-test=card-tray]")!;
  assert.equal(tray.getAttribute("role"), "toolbar");
  const icons = findAll("[data-test=card-tray] button") as HTMLElement[];
  assert.deepEqual(icons.map((b) => b.getAttribute("data-type")), ["architecture", "report"]);
  assert.equal(icons[0]!.getAttribute("aria-label"), "Demander « L'architecture (diagramme) »");
  assert.equal(text(find("[data-test=card-tray-say]")), "un artefact de plus");
  icons[0]!.focus();
  icons[0]!.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
  await set({});
  assert.equal(text(find("[data-test=card-tray-say]")), "L'architecture (diagramme)");
  assert.equal(key("ArrowRight").defaultPrevented, true);
  assert.equal(document.activeElement, icons[1]);
  icons[1]!.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
  await set({});
  assert.equal(text(find("[data-test=card-tray-say]")), "Le rapport");
  icons[1]!.click();
  assert.deepEqual(emitted.ask, [["report"]]);
  const refused = await mount(Course, { ...WISHES(), asking: { type: "report", busy: false, failure: "Refusé." } });
  assert.equal(refused.find("[data-row='tray:framing']")!.nextElementSibling!.getAttribute("role"), "alert", "a refusal of the tray is written under it");
});

test("536 once the answer is in, the focus goes to the line of the type asked", async () => {
  const { find, set } = await mount(Course, { ...WISHES(), asking: { type: "plan", busy: true, failure: "" } });
  await set({ asking: { type: "plan", busy: false, failure: "" } });
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(document.activeElement, find("[data-test=card-line-plan]"));
});

test("536:C1 an archived card draws its lines with no gesture and no tray", async () => {
  const { find, findAll } = await mount(Course, WISHES({ card: { ...detail().card, archived_at: "2026-12-01T00:00:00Z" }, demands: [asked("plan")] }));
  assert.ok(find("[data-test=card-line-plan]"));
  assert.equal(findAll("[data-test=card-course] .ibtn, [data-test=card-tray]").length, 0);
  assert.equal(text(find("[data-test=card-line-plan] .card-line__tag")), "demandée", "what was asked is still said");
});

test("523:C4 a stage's accessible name says its status, its time and its states visited more than once", async () => {
  const again = { visits: [{ entered: "a", left: "b" }, { entered: "c", left: "d" }] };
  const course = COURSE.map((g) => (g.stage === "build" ? { ...g, seconds: 25_500, steps: [step("plan", "visited"), step("implement", "visited", "impl.", again)] } : g)) as unknown as CardDetail["course"];
  const { find } = await mount(Course, { ...PROPS({ course }), stage: "build" });
  assert.equal(stageButton(find, "build").getAttribute("aria-label"), "Construction, passée, 7 h 05 min, impl. visitée 2 fois");
  assert.equal(stageButton(find, "framing").getAttribute("aria-label"), "Cadrage, passée");
});

test("544:C1 the tag of a piece the Gate waits on says why, in the words of the Director", async () => {
  const held = (type: string, kind: string, count: number) => [{ id: "validation", label: "V", on: [], options: [], reasons: [{ kind, who: "handler", what: "", type, label: "", count, line: 0 }] }];
  for (const [kind, count, say] of [["missing", 0, "manquante"], ["stale", 0, "déposée avant vos réponses"], ["stale", 3, "déposée avant vos retours"]] as const) {
    const { find } = await mount(Course, PROPS({ held: held("framing", kind, count) }));
    assert.equal(find("[data-test=card-line-framing] .card-line__tag")!.textContent!.trim(), say);
  }
});

test("630 « Échange » leads the rail, above « À vous », with the handler's session; it says the talk tab and lights up on it", async () => {
  const handler = { id: "s1", name: "card-42", status: "idle" };
  const { find, emitted, set } = await mount(Course, { ...PROPS({ handler }), tab: "demo" }, { head: () => "À vous" });
  const talk = find("[data-test=card-rail-talk]") as HTMLButtonElement;
  assert.ok(find("[data-test=card-course]")!.firstElementChild!.contains(talk), "first line of the rail");
  assert.equal(text(talk), "Échange");
  assert.ok(talk.title);
  assert.equal(talk.getAttribute("data-tab"), "echange", "the dashboard keeps it under the pointer");
  assert.equal(talk.hasAttribute("aria-current"), false);
  assert.equal(find("[data-test=card-rail-session] a")!.getAttribute("href"), "/observability/sessions/s1");
  talk.click();
  assert.deepEqual(emitted.tab, [["echange"]]);
  await set({ tab: "echange" });
  assert.equal(talk.getAttribute("aria-current"), "true");
});

test("630 with no handler the rail's « Échange » says there is no session", async () => {
  const { find } = await mount(Course, PROPS({ handler: null }));
  assert.equal(text(find("[data-test=card-rail-no-session]")), "Pas de handler");
});

test("630 the rail's « Échange » is pinned, opaque and over the course's line", () => {
  const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card.css", import.meta.url)), "utf8");
  const rule = /\.card-course__talk \{([^}]*)\}/.exec(css)![1]!;
  for (const held of [/position: sticky/, /top: 0/, /z-index: [2-9]/, /background: var\(--sk-docked\)/]) assert.match(rule, held);
});

test("a piece judged says it by an icon, its day whole beside it and the moment in full in its title (UX 55)", async () => {
  const d = PROPS().detail;
  const framing = d.groups.flatMap((g) => g.types).find((s) => s.type === "framing")!;
  const groups = [{ label: "", types: [{ ...framing, versions: framing.versions.map((v) => ({ ...v, decision: v.decision && { ...v.decision, at: "2026-11-28T10:32:00Z" } })) }, ...d.groups.flatMap((g) => g.types).filter((s) => s.type !== "framing")] }];
  const said = async () => {
    const { find } = await mount(Course, { detail: { ...d, groups }, stage: "framing", tab: "echange" } as never);
    const tag = find("[data-test=card-line-framing] .card-line__tag")!;
    return [tag.textContent!.trim(), tag.getAttribute("title"), !!tag.querySelector("[data-icon='i-lucide-gavel'], [name='i-lucide-gavel']")];
  };
  assert.deepEqual(await said(), ["28/11", "tranchée le 28/11 11:32", true]);
  await inLanguage("en", async () => { assert.match((await said())[1] as string, /^decided on Nov 28/); });
});
