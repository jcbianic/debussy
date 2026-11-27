// A card's relations as the console reads them, for the tests of what draws them: a card whose handler talked to the Director and to
// `n` delegations, in this order (architects and reviewers by turns; all done: a test sets the states it needs).
import type { CardInstrumentsRead, CardRelationsRead } from "../layers/card/app/utils/cardRelations.ts";

const T = (min: number) => `2026-11-19T10:${String(min).padStart(2, "0")}:00Z`;
const party = (key: string, o: object = {}) => ({ key, name: key, kind: "assignment", agent: "", role: "", persona: "", has_face: false, owner: "", owner_name: "", depth: 1, entered: 0, first_at: "", sessions: 1, cost_usd: 1, runs: [], states: [{ at: T(0), state: "done" }], artifacts: [], missions: [], also: [], post: "", post_name: "", board_runs: 0, ...o });
const DIRECTOR = party("director", { name: "Directeur", kind: "director", depth: 0, cost_usd: 0, states: [], sessions: 0 });
const ROOT = party("assignment:1", { name: "card-42", role: "card-handler", owner: "card:42", depth: 0, cost_usd: 4, runs: [{ session: "s1", n: 1, status: "done", started_at: T(0), ended_at: T(30) }, { session: "s1", n: 2, status: "running", started_at: T(40) }] });
const called = (k: string) => (k === "director" ? "Directeur" : k === "assignment:1" ? "card-42" : `d${Number(k.split(":")[1]) - 1}`);
const exchange = (a: string, b: string, messages: string[], down = messages.length, up = 0) => ({ a, a_name: called(a), b, b_name: called(b), messages, down, up, first_at: T(1), last_at: T(2), lateral: 0 });
const message = (id: string, sender: string, to: string, o: object = {}) => ({ id, at: T(1), kind: "message", sender, sender_name: called(sender), to, to_name: called(to), preamble: "", text: id, label: "", delivered_at: T(1), run: 1, lateral: false, ...o });

/** A deposit of `sender` (a party key), as a message of kind `deposit` to the Director; `version` is the one the tab shows. */
const deposit = (id: string, sender: string, type: string, version: number, min: number) => (message(id, sender, "director", { kind: "deposit", artifact: type, version, label: type[0]!.toUpperCase() + type.slice(1), at: T(min), run: null, delivered_at: null })) as never;
/** What a party deposited of one type, as the brick groups it: the label, the version of the last deposit and the ids. */
const artifact = (type: string, version: number, deposits: string[]) => ({ type, label: type[0]!.toUpperCase() + type.slice(1), version, deposits });

/** One mission of a party (a stacked bubble has two or more): its key, its name, its sessions and its own states. */
const mission = (key: string, name: string, states: { at: string; state: string }[] = [{ at: T(0), state: "done" }], sessions: string[] = [`s-${key}`]) => ({ key, name, title: "", sessions, first_at: T(0), states }) as never;

/** A card whose handler has talked to the Director and to `n` delegations, in this order. */
function card(n: number): CardRelationsRead {
  const delegates = Array.from({ length: n }, (_, i) => party(`assignment:${i + 2}`, { name: `d${i + 1}`, role: i % 2 ? "reviewer" : "architect", owner: "assignment:1", entered: i + 1, cost_usd: i + 1 }));
  return {
    card: 42, start: T(0), end: T(59), live: true, root: "assignment:1", root_name: "card-42",
    parties: [structuredClone(DIRECTOR), structuredClone(ROOT), ...delegates],   // fresh each time: a test that changes a party must not change the next one's
    messages: [message("m0", "director", "assignment:1"), ...delegates.map((d, i) => message(`m${i + 1}`, "assignment:1", d.key))],
    exchanges: [exchange("director", "assignment:1", ["m0"]), ...delegates.map((d, i) => exchange("assignment:1", d.key, [`m${i + 1}`]))],
  } as unknown as CardRelationsRead;
}


const call = (run: number, arg: string, o: object = {}) => ({ at: T(run), session: "s1", run, arg, ok: true, command: "", ...o });
/** What a party used: Bash (sed 3 times, grep twice, one of them failed), Read, and one skill. `tools: []` for a party that used none. */
function instruments(o: object = {}): CardInstrumentsRead {
  return {
    card: 42, party: "assignment:1", party_name: "card-42", readable: true,
    tools: [
      { name: "Bash", uses: 5, commands: [{ name: "sed", uses: 3 }, { name: "grep", uses: 2 }], calls: [call(1, "sed -n 1p a", { command: "sed" }), call(1, "grep x a", { command: "grep" }), call(2, "sed -n 2p a", { command: "sed" }), call(2, "sed -n 3p a", { command: "sed" }), call(3, "grep y a", { command: "grep", ok: false })] },
      { name: "Read", uses: 2, commands: [], calls: [call(1, "a.py"), call(2, "b.py")] },
    ],
    skills: [{ name: "tdd", uses: 2, at: [T(1), T(2)] }], connectors: [], mcp: "none", mcp_timed: true, board_runs: 0, servers_of_board: false, ...o,
  } as unknown as CardInstrumentsRead;
}

/** What a party used on MCP servers: github (5 calls in two tools), sentry (failed, 2 calls that failed) and linear (declared, never called). */
export function servers(o: object = {}): CardInstrumentsRead {
  const tool = (name: string, runs: number[], ok = true) => ({ name, uses: runs.length, commands: [], calls: runs.map((r) => call(r, `#${r}`, { ok })) });
  return instruments({
    connectors: [
      { name: "github", status: "connected", calls: 5, failing: false, tools: [tool("get_pull_request", [1, 2, 3]), tool("create_pull_request", [2, 4])] },
      { name: "sentry", status: "failed", calls: 2, failing: true, tools: [tool("search", [3, 5], false)] },
      { name: "linear", status: "connected", calls: 0, failing: false, tools: [] },
    ],
    mcp: "used", ...o,
  });
}

/** A card read as it stands at 10:59: d1 comes in at 10:05 (active, done at 10:12), d2 at 10:15, d3 at 10:25; d1 answers at 10:20. */
function staircase(): CardRelationsRead {
  const r = card(3);
  const [, root, d1, d2, d3] = r.parties as unknown as { first_at: string; states: unknown[]; runs: unknown[] }[];
  d1!.first_at = T(5); d1!.states = [{ at: T(5), state: "running" }, { at: T(12), state: "done" }]; d1!.runs = [{ session: "s2", n: 1, status: "done", started_at: T(5), ended_at: T(12), by: "assignment:1" }];
  d2!.first_at = T(15); d2!.states = [{ at: T(15), state: "running" }]; d2!.runs = [{ session: "s3", n: 1, status: "running", started_at: T(15), ended_at: null, by: "assignment:1" }];
  d3!.first_at = T(25); d3!.states = [{ at: T(25), state: "running" }]; d3!.runs = [{ session: "s4", n: 1, status: "running", started_at: T(25), ended_at: null, by: "assignment:2" }];
  root!.states = [{ at: T(0), state: "running" }, { at: T(13), state: "idle" }, { at: T(14), state: "running" }];
  const at = [1, 5, 15, 25];
  r.messages.forEach((m, i) => { m.at = T(at[i]!); });
  r.messages.push(message("m4", "assignment:2", "assignment:1", { at: T(20) }) as never);
  r.exchanges[1]!.messages.push("m4");   // d1 is assignment:2
  r.exchanges[1]!.up = 1;
  r.exchanges.forEach((x, i) => { x.first_at = T(at[i]!); x.last_at = T(i === 1 ? 20 : at[i]!); });
  return r;
}

/** The handler (assignment:1) wrote to Schubert, the lander steward of the board (post `landing`), who answered. `o` overrides Schubert's fields.
 * Named as the service names a steward: by its role (`name`), its persona beside it. */
function stewarded(o: object = {}): CardRelationsRead {
  const r = card(1);
  r.parties.push(
    party("assignment:9", { kind: "steward", name: "lander", agent: "lander", role: "lander", persona: "Schubert", owner: "board:42", depth: 0, cost_usd: 0.41, post: "stage:landing", post_name: "landing", board_runs: 1,
      runs: [{ session: "s9", n: 1, status: "done", started_at: T(2), ended_at: T(15), by: "", by_name: "" }, { session: "s9", n: 2, status: "done", started_at: T(20), ended_at: T(25), by: "", by_name: "" }], ...o }) as never,
  );
  r.messages.push(message("m20", "assignment:9", "assignment:1", { at: T(3) }) as never, message("m21", "assignment:1", "assignment:9", { at: T(4) }) as never);
  r.exchanges.push(exchange("assignment:1", "assignment:9", ["m20", "m21"], 1, 1) as never);
  return r;
}

export const relationsFixture = { stewarded, deposit, artifact, mission, T, party, exchange, message, card, instruments, servers, staircase, DIRECTOR, ROOT };
