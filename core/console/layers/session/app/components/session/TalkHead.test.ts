import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mount } from "../../../../../test/mount.ts";
import type { TalkHeadView } from "../../utils/talkHead.ts";
import TalkHead from "./TalkHead.vue";

const persona = { id: "r1", name: "Ravel", has_face: false };
const live = (more: Partial<TalkHeadView> = {}): TalkHeadView => ({ kind: "live", title: "Les tâches bloquées", cost: 1.25, working: false, full: false, ...more });
const props = (more = {}) => ({ head: live(), persona, agentTo: "/agents/r1", busy: false, retitleFailure: "", ...more });
const slots = { mark: () => "♛", session: () => "SESSION" };

test("the head is, in order: the agent, its state, the title, the cost, the session, the cross", async () => {
  const { find } = await mount(TalkHead, props(), slots);
  const order = ["talk-head-agent", "talk-head-state", "title", "talk-head-cost", "talk-head-close"].map((id) => find(`[data-test=${id}]`)!);
  order.forEach((el, i) => i && assert.ok(order[i - 1]!.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING, `${i}`));
  assert.ok(find("[data-test=talk-head]")!.textContent!.includes("SESSION"));
  assert.ok(find("[data-test=talk-head-agent]")!.textContent!.includes("♛"));
  assert.equal(find("h2 [data-test=title-text]")!.textContent, "Les tâches bloquées");
  assert.equal(find("[data-test=talk-head-cost]")!.textContent, "1,25\u00a0$US");
});

test("the name leads to the agent's page", async () => {
  const { find } = await mount(TalkHead, props());
  assert.equal(find("[data-test=talk-head-agent]")!.getAttribute("href"), "/agents/r1");
  assert.equal(find(".talk-head__name")!.textContent, "Ravel");
});

test("a live conversation says whether its agent works or is quiet", async () => {
  const quiet = await mount(TalkHead, props());
  assert.equal(quiet.find("[data-test=talk-head-state]")!.textContent, "silencieux");
  assert.equal(quiet.find("[data-test=talk-head]")!.getAttribute("data-working"), null);
  const busy = await mount(TalkHead, props({ head: live({ working: true }) }));
  assert.equal(busy.find("[data-test=talk-head-state]")!.textContent, "au travail");
  assert.equal(busy.find("[data-test=talk-head]")!.getAttribute("data-working"), "true");
});

test("a new conversation says so: no state, no pencil, no cost, no link to a session", async () => {
  const { find } = await mount(TalkHead, props({ head: { kind: "new", title: "", cost: null, working: false, full: false } }));
  assert.equal(find("[data-test=talk-head-fresh]")!.textContent, "Nouvelle conversation");
  for (const gone of ["talk-head-state", "title-edit", "talk-head-cost"]) assert.equal(find(`[data-test=${gone}]`), null);
  assert.equal(find("[data-test=talk-head]")!.textContent!.includes("SESSION"), false);
});

test("without an agent known, the crown stands alone, with no link", async () => {
  const { find } = await mount(TalkHead, props({ persona: null }), slots);
  assert.equal(find("[data-test=talk-head-agent]")!.getAttribute("href"), null);
  assert.equal(find("[data-test=talk-head-agent]")!.textContent, "♛");
});

test("an ended conversation wears its label and no state", async () => {
  for (const [kind, label] of [["archived", "Archivée"], ["done", "C'est fait"], ["dropped", "Abandonnée"]] as const) {
    const { find } = await mount(TalkHead, props({ head: live({ kind }) }));
    assert.equal(find("[data-test=talk-head-end]")!.textContent, label);
    assert.equal(find("[data-test=talk-head-state]"), null);
  }
});

test("a full conversation says so beside its title", async () => {
  const { find } = await mount(TalkHead, props({ head: live({ full: true }) }));
  assert.equal(find("[data-test=talk-head-full]")!.textContent, "pleine");
});

test("a click on the title asks to retitle it; its failure is drawn under it", async () => {
  const { find, emitted } = await mount(TalkHead, props({ retitleFailure: "Refusé" }));
  assert.equal(find("h2 .sess-title__failure")!.textContent, "Refusé");
  (find("[data-test=title-text]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const input = find("[data-test=title-input]") as HTMLInputElement;
  input.value = "Mon titre";
  input.dispatchEvent(new Event("input"));
  find(".sess-title__form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.retitle, [["Mon titre"]]);
});

test("the cross asks to dismiss", async () => {
  const { find, emitted } = await mount(TalkHead, props());
  (find("[data-test=talk-head-close]") as HTMLElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});

test("the working dot beats a bounded number of times, and only when motion is welcome", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/session.css", import.meta.url), "utf8");
  assert.match(css, /@media \(prefers-reduced-motion: no-preference\) \{ \.talk-head\[data-working\] \.talk-head__state::before \{ animation: talk-head-beat [^;]* 3; \}/);
  assert.doesNotMatch(css, /talk-head-beat[^;]*infinite/);
});

test("the menu ⋯ holds the session, the agent's page and the cost, each with its link", async () => {
  const { find, findAll } = await mount(TalkHead, props({ sessionTo: "/observability/sessions/s1" }));
  const items = findAll("[data-menu-item]");
  assert.deepEqual(items.map((i) => i.textContent), ["Session", "Ravel", "1,25\u00a0$US"]);
  assert.deepEqual(items.map((i) => i.getAttribute("href")), ["/observability/sessions/s1", "/agents/r1", null]);
  assert.ok(find("[data-test=talk-head-more]"));
});

test("a new conversation's menu holds nothing: no menu", async () => {
  const { find } = await mount(TalkHead, props({ head: { kind: "new", title: "", cost: null, working: false, full: false }, persona: null }));
  assert.equal(find("[data-test=talk-head-more]"), null);
});

test("under 1100 px the name, the state, the cost and the session give way to the menu ⋯", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/session.css", import.meta.url), "utf8");
  const narrow = /@media \(max-width: 1100px\) \{([^@]*?\n)\}/.exec(css.slice(css.indexOf(".talk-head__more")))![1]!;
  assert.match(narrow, /\.talk-head__name, \.talk-head__state, \.talk-head__cost, \.talk-head__session \{ display: none; \}/);
  assert.match(narrow, /\.talk-head__more \{ display: inline-flex; \}/);
  assert.match(narrow, /\.talk-head__title \{[^}]*text-overflow: ellipsis/);
});
