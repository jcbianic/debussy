// A card's tree in the console, without Vue or Nuxt: the reading of its relations (`cards.relations`) put in the shape the Session layer's tree
// view draws (`Tree`), so that a card's tree and its star are one reading. A column per party (the Director, the card's assignments, then
// those who spoke from outside it), an exchange between an assignment and its owner a link, a message an arrow, a run a bar. Nothing is
// grouped here that the domain did not: the exchanges, the counts and the order are the reading's. The reading holds no result of a run,
// so a link holds messages only. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { cardPartyState, type CardRelationParty, type CardRelationsRead } from "./cardRelations.ts";

type Tree = Schemas["Tree"];
type TreeNode = Schemas["TreeNode"];
type TreeMessage = Schemas["TreeMessage"];
type TreeLink = Schemas["TreeLink"];

/** What the tree says of a session from the state of its party: running or failed, else done (between two runs, or over). */
const statusOf = (p: CardRelationParty): TreeNode["status"] => {
  const state = cardPartyState(p);
  return state === "running" ? "running" : state === "failed" ? "failed" : "done";
};

export function cardTree(r: CardRelationsRead): Tree {
  const members = r.parties.filter((p) => p.kind === "assignment");
  const place = new Map(r.messages.map((m, i) => [m.id, i + 1]));
  const said = new Map(r.messages.map((m) => [m.id, m]));
  const owned = (p: CardRelationParty) => r.exchanges.find((x) => x.b === p.key && x.a === p.owner);
  const links: TreeLink[] = [], linkOf = new Map<string, number>(), linkOfMessage = new Map<string, number>();
  for (const p of members) {
    const x = owned(p);
    if (!x) continue;
    linkOf.set(p.key, links.length);
    for (const id of x.messages) linkOfMessage.set(id, links.length);
    links.push({
      owner: x.a, owner_name: x.a_name, session: x.b,
      steps: x.messages.flatMap((id) => (said.has(id) ? [{ at: said.get(id)!.at, message: place.get(id)!, run: null }] : [])), down: x.down, up: x.up, results: 0,
    });
  }
  const below = (key: string): number => (r.parties.find((p) => p.key === key)?.cost_usd ?? 0) + members.filter((p) => p.owner === key).reduce((n, p) => n + below(p.key), 0);
  const sessions = members.map((p): TreeNode => {
    const last = p.runs.at(-1);
    return {
      id: p.key, name: p.name, label: p.name, title: p.persona || p.role, role: p.role, status: statusOf(p), archived: cardPartyState(p) === "archived",
      owner: p.owner, owner_name: p.owner_name, depth: p.depth, started_at: p.runs[0]?.started_at ?? (p.first_at || r.start), ended_at: last && last.status !== "running" ? last.ended_at ?? null : null,
      cost_usd: p.cost_usd, tree_cost_usd: below(p.key),
      runs: p.runs.map((x) => ({ n: x.n, status: x.status as TreeNode["runs"][number]["status"], started_at: x.started_at, ended_at: x.ended_at ?? null, cost_usd: null, result: "" })),
      link: linkOf.get(p.key) ?? null,
    };
  });
  const messages = r.messages.map((m): TreeMessage => ({
    id: place.get(m.id)!, at: m.at, sender: m.sender, sender_name: m.sender_name, sender_run: null, session: m.to, run: m.run ?? null,
    state: m.delivered_at === null ? "pending" : "delivered", delivered_at: m.delivered_at ?? null, body: m.preamble ? `${m.preamble}\n\n${m.text}` : m.text, link: linkOfMessage.get(m.id) ?? null,
  }));
  const running = members.filter((p) => statusOf(p) === "running").length;
  return {
    root: r.root, focus: r.root, sessions, messages, links, partial: false,
    counts: { sessions: sessions.length, runs: sessions.reduce((n, s) => n + s.runs.length, 0), running, cost_usd: members.reduce((n, p) => n + p.cost_usd, 0) },
  };
}
