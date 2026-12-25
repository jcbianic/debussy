import { defineComponent, h, Suspense } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { AWAITED, COURSE_TAKEN, DEMO, FRAMING, QUESTIONS, WAITING, detail } from "../../../test/fixtures.ts";
import Region from "./PiecesRegion.vue";

const PiecesRegion = defineComponent({ props: ["card", "tab", "news"], emits: ["tab"], render() { return h(Suspense, null, { default: () => h(Region, { card: this.card, tab: this.tab, news: this.news, onTab: (t: string) => this.$emit("tab", t) }) }); } });

startEach(import.meta.url);

const PLAN = { ...FRAMING, type: "plan", label: "Le plan", count: 0, versions: [], awaited: false };
const course = detail().course.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" as const }, { type: "note", role: "free" as const }] } : g));
const read = (more = {}) => detail({ course, seen: 5, groups: [{ label: "", types: [FRAMING, QUESTIONS, DEMO, PLAN] }], awaited: [{ ...AWAITED, deposits: DEMO.versions[0]!.deposits }], waiting: [WAITING], type: { artifacts: [{ id: "note", label: "La note", form: "file", group: "" }] } as never, ...more });
const news = { talk: false, pieces: [] as string[] };
const click = (el: Element | null) => (el as HTMLElement).click();

test("the region draws « Échange », the progress, « À vous » and the pieces, from the card read under card-<n>", async () => {
  gateway.on("GET /api/cards/1", read());
  const { find, unmount } = await mount(PiecesRegion, { card: "1", tab: "demo", news });
  await settle();
  assert.ok(find("[data-test=card-course] [data-test=card-rail-talk]"));
  assert.ok(find("[data-test=card-course-progress]"));
  assert.equal(find("[data-test=card-rail-next]")!.textContent!.replace(/\s+/g, " ").trim(), "À vous 3");
  assert.ok(find("[data-test=card-line-framing]"));
  assert.ok(find("[data-test=card-rail-talk] [data-k=you]"), "the question of the talk is marked on « Échange »");
  unmount();
});

test("a card that waits for another Director does not call its reader to it (UX 98)", async () => {
  gateway.on("GET /api/cards/1", read({ for_reader: false }));
  const { find, unmount } = await mount(PiecesRegion, { card: "1", tab: "demo", news });
  await settle();
  assert.equal(find("[data-test=card-rail-next]"), null);
  unmount();
});

test("650:C7 « À vous » goes to the next thing awaited after the tab open", async () => {
  gateway.on("GET /api/cards/1", read());
  const { find, emitted, set, unmount } = await mount(PiecesRegion, { card: "1", tab: "questions", news });
  await settle();
  click(find("[data-test=card-rail-next]"));
  await set({ tab: "demo" });
  click(find("[data-test=card-rail-next]"));
  assert.deepEqual(emitted.tab, [["demo"], ["echange"]]);
  unmount();
});

test("an unread message of the handler is a dot on « Échange », and counts for nothing", async () => {
  gateway.on("GET /api/cards/1", read({ waiting: [], awaited: [], groups: [{ label: "", types: [FRAMING] }], handler: { id: "s1", name: "card-1", status: "idle" } as never }));
  const { find, unmount } = await mount(PiecesRegion, { card: "1", tab: "framing", news: { talk: true, pieces: [] } });
  await settle();
  assert.ok(find("[data-test=card-rail-talk] [data-k=new]"));
  assert.equal(find("[data-test=card-rail-next]"), null);
  unmount();
});

test("the hand asks then reads again; the refusal is written under the line", async () => {
  gateway.on("GET /api/cards/1", read());
  gateway.on("POST /api/cards/1/demand", {});
  const { find, unmount } = await mount(PiecesRegion, { card: "1", tab: "demo", news });
  await settle();
  const before = gateway.to("GET /api/cards/1").length;
  click(find("[data-test=card-ask-plan]"));
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/demand").at(-1)!.body, { anytime: true, optional: ["plan"] });
  assert.ok(gateway.to("GET /api/cards/1").length > before);
  gateway.on("POST /api/cards/1/demand", () => { throw gateway.failure(409, "Le board n'accepte pas « La note »."); });
  click(find("[data-test=card-ask-note]"));
  await settle();
  assert.match(find("[role=alert]")!.textContent!, /n'accepte pas/);
  unmount();
});

test("630 the rail's « Échange » is pinned and opaque; under 900 px the index folds, with no height capped", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/card.css", import.meta.url), "utf8");
  const rule = /\.card-course__talk \{([^}]*)\}/.exec(css)![1]!;
  for (const held of [/position: sticky/, /top: 0/, /z-index: [2-9]/, /background: var\(--sk-docked\)/]) assert.match(rule, held);
  assert.match(css, /\.card-fold \{ display: none; \}/);
  assert.match(css, /\.card-fold\[aria-expanded="false"\] ~ \.card-index \{ display: none; \}/);
  assert.doesNotMatch(css, /max-height: 40dvh/);
  assert.ok(css.lastIndexOf(".card-course__talk { display: none; }") > css.indexOf(".card-course__talk { position: sticky"), "650 under 900 px the bar holds « Échange »: the rail's is hidden, after its base rule so that it wins");
});

test("675:C8 on the cadrage, « À vous 2 » goes to the prototype", async () => {
  const PROTO = { ...FRAMING, type: "prototype", label: "Le prototype", form: "prototype", count: 1, versions: [{ ...FRAMING.versions[1]!, decision: null, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, id: 2, type: "prototype" }] }] };
  const under = detail().course.map((g) => (g.stage === "framing" ? { ...g, decisions: [{ ...COURSE_TAKEN, status: "awaited", green: false, pieces: [...COURSE_TAKEN.pieces, { type: "prototype", role: "answer" }] }] } : g)) as never;
  gateway.on("GET /api/cards/1", read({ course: under, groups: [{ label: "", types: [{ ...FRAMING, awaited: true }, PROTO] }], waiting: [], awaited: [{ ...AWAITED, id: "framing", deposits: FRAMING.versions[1]!.deposits }] }));
  const { find, emitted, unmount } = await mount(PiecesRegion, { card: "1", tab: "framing", news });
  await settle();
  assert.equal(find("[data-test=card-rail-next]")!.textContent!.replace(/\s+/g, " ").trim(), "À vous 2");
  click(find("[data-test=card-rail-next]"));
  assert.deepEqual(emitted.tab, [["prototype"]]);
  unmount();
});
