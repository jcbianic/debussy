// A day of the journal as a network (card 671): who exchanged with what, minute by minute. Pure, and what holds at minute `i`
// depends on the lines up to `i` alone, so that a day followed live and the same day replayed draw one network.
import type { JournalLine } from "../../../../app/utils/journal.ts";
import { agentFaceUrl } from "../../../../app/utils/persona.ts";
import { isDirectorKey } from "../../../../app/utils/role.ts";
import type { components } from "../../../../app/utils/gateway.gen.ts";

export interface DayBoard { id: string; name: string; color: string }
/** What a run called, under its agent: skills and MCP servers, dated by the run's start. */
export type DayCall = components["schemas"]["AgentCalls"];
export type DayNodeType = "a" | "c" | "f" | "r" | "s" | "m";
/** An agent (`a`), a card (`c`), a form of artifact (`f`), a repository or site (`r`), a skill (`s`) or an MCP server (`m`), born at the minute `born` of the one `from`, `rank`th of its group. */
export interface DayNode { id: string; type: DayNodeType; group: string; name: string; title: string; born: number; from: string; rank: number; director: boolean; actor: string; face: string; player: string }
export interface DayGroup { id: string; type: "b" | "f" | "r" | "s" | "m"; name: string; hue: string; born: number }
/** `n` lines of one minute that went the same way: `path` from who wrote them (`*`: Debussy) to where they ended. Or `n` calls (`skill`,
 *  `mcp`), with no line: from a skill to the agent who loads it, from an agent to the server they call. */
export interface DayExchange { i: number; path: string[]; kind: string; n: number; lines: JournalLine[] }
export interface DayNet { day: string; minutes: string[]; nodes: DayNode[]; groups: DayGroup[]; exchanges: DayExchange[] }

const HUES = ["teal", "violet", "orange", "green", "red"];

/** One colour a board, in the order of the list: its own when it is one of the five and free, else the first free; five taken, they are shared. */
function boardHues(boards: readonly DayBoard[]): Map<string, string> {
  const hues = new Map<string, string>();
  let taken = new Set<string>();
  for (const b of boards) {
    if (taken.size === HUES.length) taken = new Set();
    const hue = HUES.includes(b.color) && !taken.has(b.color) ? b.color : HUES.find((h) => !taken.has(h))!;
    taken.add(hue);
    hues.set(b.id, hue);
  }
  return hues;
}

const typeName = (label: string) => label.replace(/\s*\([^)]*\)/g, "").replace(/^(l['’]|(le|la|les|un|une|des|the|an?)\s+)/i, "").trim();

/** Where a deposit ends: the repository or the site of its link, else the form of its artifact. */
function deposited(file: NonNullable<JournalLine["file"]>): { id: string; type: "f" | "r"; name: string; title: string; kind: string } {
  const url = URL.parse(file.url);
  if (url && /^https?:$/.test(url.protocol)) {
    const host = url.hostname.replace(/^www\./, "");
    const [, owner, repo, what, number] = url.pathname.split("/");
    if (host === "github.com" && owner && repo) return { id: `r:${owner}/${repo}`, type: "r", name: repo, title: `${owner}/${repo}`, kind: what === "pull" && /^\d+$/.test(number ?? "") ? "pr" : "attaches" };
    const word = host.split(".").at(-2) ?? host;
    return { id: `r:${host}`, type: "r", name: /^\d+$/.test(word) ? host : word[0]!.toUpperCase() + word.slice(1), title: host, kind: "attaches" };
  }
  const name = typeName(file.label) || file.name;
  return { id: `f:${file.form === "file" ? name : file.form}`, type: "f", name, title: name, kind: "attaches" };
}

const callee = (id: string) => id.startsWith("s:") || id.startsWith("m:");
export const isDayCall = (e: DayExchange) => e.kind === "skill" || e.kind === "mcp";

export function dayNetwork(day: string, lines: readonly JournalLine[], boards: readonly DayBoard[], calls: readonly DayCall[] = []): DayNet {
  const hues = boardHues(boards);
  const net: DayNet = { day, minutes: [], nodes: [], groups: [], exchanges: [] };
  const nodes = new Map<string, DayNode>(), groups = new Map<string, DayGroup>(), ranks = new Map<string, number>(), same = new Map<string, DayExchange>();
  let i = -1;
  const group = (id: string, type: DayGroup["type"], name = "", hue = "") => { if (!groups.has(id)) groups.set(id, { id, type, name, hue, born: i }); return id; };
  const board = (ref: string, name: string) => group(`b:${ref}`, "b", boards.find((b) => b.id === ref)?.name ?? name, hues.get(ref) ?? "gone");
  const node = (id: string, n: Omit<DayNode, "id" | "born" | "rank" | "director" | "actor" | "face" | "player"> & Partial<Pick<DayNode, "director" | "actor" | "face" | "player">>) => {
    if (!nodes.has(id)) {
      const rank = ranks.get(n.group) ?? 0;
      ranks.set(n.group, rank + 1);
      nodes.set(id, { director: false, actor: "", face: "", player: "", ...n, id, born: i, rank });
    }
    return id;
  };

  const enter = (at: string) => { const minute = at.slice(11, 16); if (net.minutes[i] !== minute) i = net.minutes.push(minute) - 1; };
  const exchange = (path: string[], kind: string, n: number, l?: JournalLine) => {
    const key = `${i}|${path.join(">")}|${kind}`;
    const e = same.get(key);
    if (e) { e.n += n; if (l) e.lines.push(l); return; }
    const born = { i, path, kind, n, lines: l ? [l] : [] };
    same.set(key, born);
    net.exchanges.push(born);
  };
  const call = (c: DayCall) => {
    const who = node(`a:${c.player}`, { type: "a", group: "a", name: c.player_name, title: c.player_name, from: "*", face: c.has_face ? c.player : "", player: c.player });
    for (const [name, n] of Object.entries(c.skills)) {
      group("s", "s", "", "yellow");
      exchange([node(`s:${name}`, { type: "s", group: "s", name, title: name, from: who }), who], "skill", n);
    }
    for (const [name, n] of Object.entries(c.servers)) {
      group("m", "m", "", "ink3");
      exchange([who, node(`m:${name}`, { type: "m", group: "m", name, title: name, from: who })], "mcp", n);
    }
  };

  const events = [...lines.map((l) => ({ at: l.at, l, c: undefined })), ...calls.map((c) => ({ at: c.at, l: undefined, c }))]
    .filter((x) => x.at.startsWith(day))
    .sort((a, b) => a.at.localeCompare(b.at) || (a.l && b.l ? a.l.id - b.l.id : Number(!a.l) - Number(!b.l) || a.c!.player.localeCompare(b.c!.player)));
  for (const { at, l, c } of events) {
    enter(at);
    if (!l) { call(c!); continue; }
    const engine = l.actor === "engine" || l.actor.startsWith("engine:");
    const who = engine ? "*" : node(`a:${l.player || l.actor}`, { type: "a", group: "a", name: l.player_name || l.actor_name, title: l.player_name || l.actor_name, from: "*", director: isDirectorKey(l.actor), actor: l.actor, face: l.has_face ? l.player : "", player: l.player });
    const [kind = "", ref = ""] = l.owner.split(":");
    const path = [who];
    let shape = l.role === "moves" && l.state_end === "success" ? "delivers" : l.role as string;
    if (kind === "board") path.push(board(ref, l.owner_name));
    else {
      const gid = board(l.parent.replace(/^board:/, ""), l.parent_name);
      path.push(node(`c:${ref}`, { type: "c", group: gid, name: ref, title: l.owner_name, from: who }));
      if (l.role === "attaches" && l.file) {
        const to = deposited(l.file);
        group(to.type, to.type, "", to.type === "f" ? "blue" : "ink");
        path.push(node(to.id, { type: to.type, group: to.type, name: to.name, title: to.title, from: path[1]! }));
        shape = to.kind;
      }
    }
    exchange(path, shape, 1, l);
  }
  net.nodes = [...nodes.values()];
  net.groups = [...groups.values()];
  return net;
}

/** The day at its minute `i`: how many lines each node and group took part in (a skill or a server: how many calls), what that minute lights, the cards delivered and the counts. */
export function dayFrame(net: DayNet, i: number) {
  const count: Record<string, number> = {}, lit = new Set<string>(), done = new Set<string>();
  let lines = 0, artifacts = 0, prs = 0, mcp = 0;
  for (const e of net.exchanges) {
    if (e.i > i) break;
    const call = isDayCall(e);
    for (const p of e.path) { if (!call || callee(p)) count[p] = (count[p] ?? 0) + e.n; if (e.i === i) lit.add(p); }
    if (e.kind === "mcp") mcp += e.n;
    if (call) continue;
    lines += e.n;
    if (e.kind === "pr") prs += e.n;
    if (e.kind === "pr" || e.kind === "attaches") artifacts += e.n;
    if (e.kind === "delivers") done.add(e.path[1]!);
    else if (e.kind === "moves") done.delete(e.path[1]!);
  }
  const there = net.nodes.filter((n) => n.born <= i);
  const facts = { lines, cards: there.filter((n) => n.type === "c").length, agents: there.filter((n) => n.type === "a" && !n.director).length, artifacts, prs, skills: there.filter((n) => n.type === "s").length, mcp };
  return { count, lit, done, facts };
}

/** The network with what the console says of a Director, of a tool group and of a card without a board, in the reader's language. */
export function dayWords(net: DayNet, t: (key: "shell.director.name" | "board.network.artifacts" | "board.network.repositories" | "board.network.skills" | "board.network.mcp" | "board.network.noBoard") => string): DayNet {
  return {
    ...net,
    nodes: net.nodes.map((n) => (n.director && n.name === n.actor ? { ...n, name: t("shell.director.name") } : n)),
    groups: net.groups.map((g) => ({ ...g, name: g.type === "f" ? t("board.network.artifacts") : g.type === "r" ? t("board.network.repositories") : g.type === "s" ? t("board.network.skills") : g.type === "m" ? t("board.network.mcp") : g.name || t("board.network.noBoard") })),
  };
}

/** The image of a node: an agent's face, or the reader's own for them and for the anonymous Director (the one image the console serves). */
export function dayFace(n: DayNode, director: { key: string; has_avatar: boolean } | null): string {
  if (!n.director) return n.face ? agentFaceUrl(n.face) : "";
  return (n.actor === director?.key || !n.actor.includes(":")) && director?.has_avatar ? "/api/director/avatar" : "";
}
