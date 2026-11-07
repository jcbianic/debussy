import { test } from "node:test";
import assert from "node:assert/strict";
import { presentExchanges, rowLabel, rowText, verdictWord, visibleRows, type ExchangesFacts } from "./exchangesView.ts";
import { L } from "./labels.ts";
import type { ExchangeRow } from "./exchanges.ts";

const E = L.card.exchanges;
const ask = (id: string, over = {}) => ({ id, text: id, status: "open", options: [], ...over });
const row = (id: string, over: Partial<ExchangeRow> = {}): ExchangeRow => ({ id, at: "2026-11-01T10:00:00Z", side: "left", from: "orchestrator", kind: "say", asks: [], closed: [], awaiting: false, ...over }) as unknown as ExchangeRow;
const facts = (over: Partial<ExchangesFacts> = {}): ExchangesFacts => ({ x: undefined, rows: [], can: { answer: true, message: true }, closed: false, canVerdict: true, sending: () => false, ...over });

test("canPick : une question ouverte hors validation, que le cœur laisse répondre et qu'aucun envoi n'occupe", () => {
  const r = row("r");
  const vm = presentExchanges(facts());
  assert.equal(vm.canPick(ask("a") as never, r), true);
  assert.equal(vm.canPick(ask("a", { status: "answered" }) as never, r), false);
  assert.equal(vm.canPick(ask("a", { validate: true }) as never, r), false);
  assert.equal(vm.canPick(ask("a") as never, row("r", { closed: ["a"] })), false);
  assert.equal(presentExchanges(facts({ can: { answer: false, message: true } })).canPick(ask("a") as never, r), false);
  assert.equal(presentExchanges(facts({ sending: (k) => k === "answer:a" })).canPick(ask("a") as never, r), false);
});

test("sans question de conception ouverte, le texte libre part en message ; carte close : plus de réponse libre", () => {
  const vm = presentExchanges(facts());
  assert.deepEqual([vm.design, vm.canReply, vm.replySending], [undefined, true, false]);
  assert.equal(presentExchanges(facts({ can: { answer: true, message: false } })).canReply, false);
  assert.equal(presentExchanges(facts({ closed: true })).canReply, false);
  assert.equal(presentExchanges(facts({ sending: (k) => k === "message" })).replySending, true);
});

test("les apartés se comptent et se masquent", () => {
  const rows = [row("1"), row("2", { side: "aside" }), row("3", { side: "aside" }), row("4", { side: "right" })];
  assert.equal(presentExchanges(facts({ rows })).notes, 2);
  assert.equal(visibleRows(rows, true).length, 4);
  assert.deepEqual(visibleRows(rows, false).map((r) => r.id), ["1", "4"]);
});

test("rowLabel : ce que fait une ligne", () => {
  assert.equal(rowLabel(row("a", { kind: "armed" })), E.armed);
  assert.equal(rowLabel(row("a", { kind: "ask", asks: [ask("q", { validate: true }) as never] })), E.validate);
  assert.equal(rowLabel(row("a", { kind: "ask", asks: [ask("q") as never] })), E.ask);
  assert.equal(rowLabel(row("a", { kind: "proof", proof: { note: true } as never })), E.note);
  assert.equal(rowLabel(row("a", { kind: "proof", proof: { note: false } as never })), E.proof);
  assert.equal(rowLabel(row("a", { kind: "say" })), E.say.update);
});

test("rowText : le texte d'une ligne, ou le verdict + la question + ce qui a été dit pour une réponse", () => {
  assert.equal(rowText(row("a", { text: "bonjour" })), "bonjour");
  assert.equal(rowText(row("a")), "");
  assert.equal(rowText(row("a", { kind: "answer", answer: { verdict: "go", text: "ok" } as never, about: { text: "q", label: "Option A" } })), "Go · Option A · ok");
  assert.equal(rowText(row("a", { kind: "answer", answer: { text: "libre" } as never })), "libre");
  assert.deepEqual([verdictWord("reframe"), verdictWord("zz"), verdictWord()], ["Ajuster", undefined, undefined]);
});
