// A day of the journal as a network (card 671): who exchanged with what, minute by minute. Pure, and what holds at minute `i`
// depends on the lines up to `i` alone, so that a day followed live and the same day replayed draw one network.
import type { JournalLine } from "../../../../app/utils/journal.ts";
import { agentFaceUrl } from "../../../../app/utils/persona.ts";
import { isDirectorKey } from "../../../../app/utils/role.ts";

export interface DayBoard { id: string; name: string; color: string }
export type DayNodeType = "a" | "c" | "f" | "r";
/** An agent (`a`), a card (`c`), a form of artifact (`f`) or a repository or site (`r`), born at the minute `born` of the one `from`, `rank`th of its group. */
export interface DayNode { id: string; type: DayNodeType; group: string; name: string; title: string; born: number; from: string; rank: number; director: boolean; actor: string; face: string; player: string }
export interface DayGroup { id: string; type: "b" | "f" | "r"; name: string; hue: string; born: number }
/** `n` lines of one minute that went the same way: `path` from who wrote them (`*`: Debussy) to where they ended. */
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

export function dayNetwork(day: string, lines: readonly JournalLine[], boards: readonly DayBoard[]): DayNet {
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

  for (const l of lines.filter((x) => x.at.startsWith(day)).sort((a, b) => a.at.localeCompare(b.at) || a.id - b.id)) {
    const minute = l.at.slice(11, 16);
    if (net.minutes[i] !== minute) i = net.minutes.push(minute) - 1;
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
    const key = `${i}|${path.join(">")}|${shape}`;
    const before = same.get(key);
    if (before) { before.n += 1; before.lines.push(l); }
    else { const e = { i, path, kind: shape, n: 1, lines: [l] }; same.set(key, e); net.exchanges.push(e); }
  }
  net.nodes = [...nodes.values()];
  net.groups = [...groups.values()];
  return net;
}

/** The day at its minute `i`: how many lines each node and group took part in, what that minute lights, the cards delivered and the counts. */
export function dayFrame(net: DayNet, i: number) {
  const count: Record<string, number> = {}, lit = new Set<string>(), done = new Set<string>();
  let lines = 0, artifacts = 0, prs = 0;
  for (const e of net.exchanges) {
    if (e.i > i) break;
    for (const p of e.path) { count[p] = (count[p] ?? 0) + e.n; if (e.i === i) lit.add(p); }
    lines += e.n;
    if (e.kind === "pr") prs += e.n;
    if (e.kind === "pr" || e.kind === "attaches") artifacts += e.n;
    if (e.kind === "delivers") done.add(e.path[1]!);
    else if (e.kind === "moves") done.delete(e.path[1]!);
  }
  const there = net.nodes.filter((n) => n.born <= i);
  const facts = { lines, cards: there.filter((n) => n.type === "c").length, agents: there.filter((n) => n.type === "a" && !n.director).length, artifacts, prs };
  return { count, lit, done, facts };
}

/** The network with what the console says of a Director, of a tool group and of a card without a board, in the reader's language. */
export function dayWords(net: DayNet, t: (key: "shell.director.name" | "board.network.artifacts" | "board.network.repositories" | "board.network.noBoard") => string): DayNet {
  return {
    ...net,
    nodes: net.nodes.map((n) => (n.director && n.name === n.actor ? { ...n, name: t("shell.director.name") } : n)),
    groups: net.groups.map((g) => ({ ...g, name: g.type === "f" ? t("board.network.artifacts") : g.type === "r" ? t("board.network.repositories") : g.name || t("board.network.noBoard") })),
  };
}

/** The image of a node: an agent's face, or the reader's own for them and for the anonymous Director (the one image the console serves). */
export function dayFace(n: DayNode, director: { key: string; has_avatar: boolean } | null): string {
  if (!n.director) return n.face ? agentFaceUrl(n.face) : "";
  return (n.actor === director?.key || !n.actor.includes(":")) && director?.has_avatar ? "/api/director/avatar" : "";
}
