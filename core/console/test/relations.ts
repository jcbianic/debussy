// A card's relations as the console reads them, for the tests of what draws them: a card whose orchestrator talked to the Director and to
// `n` delegations, in this order (architects and reviewers by turns; all done: a test sets the states it needs).
import type { CardRelationsRead } from "../layers/card/app/utils/cardRelations.ts";

const T = (min: number) => `2026-11-19T10:${String(min).padStart(2, "0")}:00Z`;
const party = (key: string, o: object = {}) => ({ key, name: key, kind: "assignment", agent: "", role: "", persona: "", has_face: false, owner: "", owner_name: "", depth: 1, entered: 0, first_at: "", sessions: 1, cost_usd: 1, runs: [], states: [{ at: T(0), state: "done" }], ...o });
const DIRECTOR = party("director", { name: "Directeur", kind: "director", depth: 0, cost_usd: 0, states: [], sessions: 0 });
const ROOT = party("assignment:1", { name: "card-42", role: "orchestrator", owner: "card:42", depth: 0, cost_usd: 4, runs: [{ session: "s1", n: 1, status: "done", started_at: T(0), ended_at: T(30) }, { session: "s1", n: 2, status: "running", started_at: T(40) }] });
const called = (k: string) => (k === "director" ? "Directeur" : k === "assignment:1" ? "card-42" : `d${Number(k.split(":")[1]) - 1}`);
const exchange = (a: string, b: string, messages: string[], down = messages.length, up = 0) => ({ a, a_name: called(a), b, b_name: called(b), messages, down, up, first_at: T(1), last_at: T(2) });
const message = (id: string, sender: string, to: string, o: object = {}) => ({ id, at: T(1), kind: "message", sender, sender_name: called(sender), to, to_name: called(to), preamble: "", text: id, label: "", delivered_at: T(1), run: 1, ...o });

/** A card whose orchestrator has talked to the Director and to `n` delegations, in this order. */
function card(n: number): CardRelationsRead {
  const delegates = Array.from({ length: n }, (_, i) => party(`assignment:${i + 2}`, { name: `d${i + 1}`, role: i % 2 ? "reviewer" : "architect", owner: "assignment:1", entered: i + 1, cost_usd: i + 1 }));
  return {
    card: 42, start: T(0), end: T(59), live: true, root: "assignment:1", root_name: "card-42",
    parties: [structuredClone(DIRECTOR), structuredClone(ROOT), ...delegates],   // fresh each time: a test that changes a party must not change the next one's
    messages: [message("m0", "director", "assignment:1"), ...delegates.map((d, i) => message(`m${i + 1}`, "assignment:1", d.key))],
    exchanges: [exchange("director", "assignment:1", ["m0"]), ...delegates.map((d, i) => exchange("assignment:1", d.key, [`m${i + 1}`]))],
  } as unknown as CardRelationsRead;
}


export const relationsFixture = { T, party, exchange, message, card, DIRECTOR, ROOT };
