// The Home « all at once » (card 298): what the Home must hold at every width. Shared by the e2e (`home.e2e.test.mjs`) and the demo walk, so that the check and
// the shots look at the same page. `homeCase(instance, context)` prepares real data where it is cheap (a work board with a long name, a post's board with three
// requests, one with a long title) and forces what costs too much to reach (a paused board with everything at once; the machine at « warn », which makes the long
// sentence of the band) by merging into the gateway's real answer, so that its shape stays the gateway's. It returns the ids the checks need.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export const WORK = "wrkpay";   // ids of the emitted form (6 characters), adopted below
export const POST = "reqpst";
const WORK_TOML = `[board]
name = "Refonte du parcours de paiement"
[[types]]
id = "work"
[[states]]
id = "framing"
`;
const POST_TOML = `[board]\nmodel = "poste"\nname = "Requêtes"\n`;
const TITLES = ["Relire le contrat d'hébergement", "Une demande au titre vraiment long, qui doit passer à la ligne sur un téléphone sans rien chevaucher", "Mettre à jour la page d'accueil"];
// What the paused board shows: every mark at once.
const ALL = { paused: true, awaiting: 2, running: 3, queued: 4, failed: 2, delivered_7d: 12 };

async function until(what, ask) {
  for (let i = 0; i < 150; i++) { const r = ask(); if (r.status === 0) return r; await new Promise((done) => setTimeout(done, 200)); }
  throw new Error(`${what} never answered: ${ask().stderr}`);
}

/** Prepares the case on a throwaway `instance` and forces the rest on `context` (routes stay until the context closes). Returns `{ work, post, cards }`. */
export async function homeCase(instance, context) {
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${WORK}.toml`), WORK_TOML);
  writeFileSync(join(instance.instance, "boards", `${POST}.toml`), POST_TOML);
  assert(instance.adopt("board", WORK, POST).status === 0, "the boards are not adopted");
  for (const id of [WORK, POST]) await until(`the board ${id}`, () => instance.debussy("board", "show", "--id", id));
  const cards = [];
  for (const title of TITLES) {
    const made = await until("the card", () => instance.debussy("card", "create", "--board", POST, "--title", title, "--json"));
    cards.push(JSON.parse(made.stdout).id);
  }
  // Merged into the real answer: only the fields aimed at change.
  await context.route("**/api/cards/stats", async (route) => {
    const real = await route.fetch();
    const body = await real.json();
    const lines = Array.isArray(body) ? body : body.boards ?? body.lines;
    for (const line of lines) if (line.board === WORK) Object.assign(line, ALL);
    await route.fulfill({ response: real, json: body });
  });
  await context.route("**/api/host", async (route) => {
    const real = await route.fetch();
    await route.fulfill({ response: real, json: { ...(await real.json()), level: "warn" } });
  });
  return { work: WORK, post: POST, cards };
}

function assert(ok, why) { if (!ok) throw new Error(why); }

// The threads of the panel (card 423): three conversations at the Director's hand and a learning, forced into the gateway's answer (no run, no agent: nothing here is reached cheaply),
// with their sessions and the reply that sends one back to work. The state is the case's: once « a » is replied to, the next read says it is the agent's, which is how the suite is shown
// not to follow the list's order. Returns `{ titles, replied }`: the titles in the order of the list, and what was sent.
export async function threadsCase(context) {
  const now = Date.now();
  const hand = (who, min) => ({ who, said: `Dit par ${who}`, since: new Date(now - min * 60_000).toISOString() });
  const session = (id, title) => ({ id, name: id, title, status: "done", owner: "", harness: "claude", label: "", model: "", effort: "", cwd: "", role: "", role_name: "", requester: "", requester_name: "", owner_name: "", thread: "", said: "", failure: "", heard: "", held: "", held_at: "", held_why: "", cut_at: "", started_at: "", ended_at: null, archived: false, archived_at: null, archived_reason: "", awaits: false, context: null, cost_usd: 0, pending: 0, pending_since: "", runner: "", runs: 0, sub_sessions: 0, tree_active: 0, tree_cost_usd: 0, tree_pending: 0 });
  const state = { a: "director" };
  const titles = ["Premier fil", "Deuxième fil", "Troisième fil"];
  const conversation = (key, title, who, min) => ({
    kind: "instance", about: "", about_name: "", board: "", board_name: "",
    assignment: { key, name: key, title, label: "", role: "r", role_name: "Ravel", hand: hand(who, min), outcome: "", current: session(`s-${key}`, title), id: 1, archived: false, born_at: "", cost_usd: 0, cwd: "", due: false, effort: "", model: "", owner: "", owner_name: "", read_only: false, requester: "", requester_name: "", sessions: 1, thread: "", working: false },
  });
  const replied = [];
  const closed = [];   // the conversations closed, by their key and outcome: they leave the list the gateway gives
  await context.route("**/api/instance/conversations", (route) => route.fulfill({ json: { conversations: [
    conversation("a", titles[0], state.a, 30), conversation("b", titles[1], "director", 20), conversation("c", titles[2], "director", 10),
  ].filter((c) => !closed.some((x) => x.key === c.assignment.key)) } }));
  await context.route(/\/api\/assignments\/[abc]\/close$/, (route) => { closed.push({ key: route.request().url().split("/").at(-2), outcome: route.request().postDataJSON()?.outcome }); return route.fulfill({ json: { outcome: "closed", why: "" } }); });
  for (const key of ["a", "b", "c"]) {
    await context.route(new RegExp(`/api/sessions/s-${key}(\\?.*)?$`), (route) => route.request().method() === "GET" ? route.fulfill({ json: { session: session(`s-${key}`, titles[key.charCodeAt(0) - 97]), runs: [], messages: [] } }) : route.fallback());
    await context.route(new RegExp(`/api/sessions/s-${key}/trace$`), (route) => route.fulfill({ json: { runs: [] } }));
    await context.route(new RegExp(`/api/sessions/s-${key}/messages$`), (route) => { replied.push(key); if (key === "a") state.a = "agent"; return route.fulfill({ json: { outcome: "resumed", why: "" } }); });
  }
  return { titles, replied, closed };
}
