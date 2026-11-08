// L'arbre d'une session côté console, sans Vue ni Nuxt : ses formes (générées depuis l'OpenAPI de la passerelle), les paires à montrer
// et la géométrie de la séquence (une colonne par session, une rangée par événement, les runs en barres d'activation). Les liens (ce qu'une
// sous-session et son propriétaire se sont dit, et les résultats de ses runs) sont faits par la brique (`tree.links`) : la console ne fait
// que les montrer, et ne regroupe elle-même que ce qui a été dit hors lien (le Directeur, une sœur, quelqu'un d'ailleurs). Testé par `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";

export type TreeRun = Schemas["TreeRun"];
export type TreeNode = Schemas["TreeNode"];
export type TreeMessage = Schemas["TreeMessage"];
export type TreeLink = Schemas["TreeLink"];
export type Tree = Schemas["Tree"];

export const DIRECTOR = "director";
/** How many colours a skin gives to roles (`--sk-role-1` … `--sk-role-N`), besides the Director's and the neutral one. */
export const ROLE_HUES = 7;

/** The colour slot of a role, knowing none: a role is a free word, so the same word always lands in the same of the ROLE_HUES slots
 * (FNV-1a of its characters); no role is neutral (`none`). */
export function roleHue(role: string): string {
  if (!role) return "none";
  let h = 0x811c9dc5;
  for (const ch of role) h = Math.imul(h ^ ch.codePointAt(0)!, 0x01000193) >>> 0;
  return String(1 + (h % ROLE_HUES));
}

/** The colour slot of a party: the Director keeps its own, a session or an outsider takes its role's. */
const partyHue = (p: Party | undefined): string => (p?.id === DIRECTOR ? "director" : roleHue(p?.role ?? ""));

/** Celui qui parle ou à qui l'on parle : le Directeur, une session de l'arbre, ou quelqu'un hors de l'arbre (son nom, sans rôle). */
export interface Party { id: string; name: string; role: string; title: string; inTree: boolean }

export function partiesOf(tree: Tree): Map<string, Party> {
  const out = new Map<string, Party>([[DIRECTOR, { id: DIRECTOR, name: "Directeur", role: "", title: "console", inTree: false }]]);
  for (const s of tree.sessions) out.set(s.id, { id: s.id, name: s.name, role: s.role, title: s.title, inTree: true });
  for (const m of tree.messages) if (!out.has(m.sender)) out.set(m.sender, { id: m.sender, name: m.sender_name, role: "", title: "hors de l'arbre", inTree: false });
  return out;
}

export type PairKind = "link" | "director" | "side";
/** Deux parties et ce qu'elles se sont dit. Un lien de la brique : (propriétaire, sous-session), `link` son index dans `tree.links`.
 * Sinon, un regroupement d'affichage de ce qui a été dit hors lien : les messages du Directeur, ou d'une sœur. */
export interface Pair { a: string; b: string; kind: PairKind; link?: number }

const keyOf = (a: string, b: string) => [a, b].sort().join("|");
const sameParties = (p: Pair, a: string, b: string) => keyOf(p.a, p.b) === keyOf(a, b);

/** Les paires à montrer : d'abord les liens, tels que la brique les a faits (dans l'ordre de l'arbre : la paire i est le lien i), puis ce
 * qui a été dit hors lien, par parties, dans l'ordre des messages. */
export function buildPairs(tree: Tree): Pair[] {
  const pairs: Pair[] = tree.links.map((l, i) => ({ a: l.owner, b: l.session, kind: "link", link: i }));
  for (const m of tree.messages) {
    if (m.link !== null || pairs.some((p) => p.kind !== "link" && sameParties(p, m.sender, m.session))) continue;
    pairs.push({ a: m.sender, b: m.session, kind: m.sender === DIRECTOR ? "director" : "side" });
  }
  return pairs;
}

/** L'index de la paire où montrer un message : son lien, ou le regroupement de ses parties. */
const pairOf = (pairs: Pair[], m: TreeMessage) => (m.link !== null ? m.link : pairs.findIndex((p) => p.kind !== "link" && sameParties(p, m.sender, m.session)));

/** L'index de la paire de deux parties (dans un sens ou l'autre), -1 si elles ne se sont rien dit. */
export const pairIndex = (pairs: Pair[], a: string, b: string) => pairs.findIndex((p) => sameParties(p, a, b));

export type Item =
  | { kind: "msg"; id: string; at: string; message: TreeMessage }
  | { kind: "result"; id: string; at: string; session: TreeNode; run: TreeRun };

export const messageId = (m: TreeMessage) => `m${m.id}`;
export const resultId = (s: TreeNode, r: TreeRun) => `${s.id}-r${r.n}`;
const ms = (iso: string) => Date.parse(iso);
/** « 2026-11-08T14:23:05Z » → « 14:23 » (UTC, comme le registre). */
export const hm = (iso: string) => /T(\d{2}:\d{2})/.exec(iso)?.[1] ?? "—";
const minutes = (a: string, b: string | number) => Math.round(((typeof b === "number" ? b : ms(b)) - ms(a)) / 60000);

const byTime = (x: { at: string; kind: string }, y: { at: string; kind: string }) =>
  ms(x.at) - ms(y.at) || (x.kind === y.kind ? 0 : x.kind === "msg" ? -1 : 1);

/** Les éléments d'un lien, dans l'ordre où la brique les a mis : ses messages et les résultats des runs de la sous-session. */
function linkItems(tree: Tree, link: TreeLink): Item[] {
  const said = new Map(tree.messages.map((m) => [m.id, m]));
  const child = tree.sessions.find((s) => s.id === link.session)!;
  return link.steps.flatMap((step): Item[] => {
    const m = step.message !== null ? said.get(step.message) : undefined;
    if (m) return [{ kind: "msg", id: messageId(m), at: m.at, message: m }];
    const r = child.runs.find((x) => x.n === step.run);
    return r ? [{ kind: "result", id: resultId(child, r), at: step.at, session: child, run: r }] : [];
  });
}

/** Ce qu'une paire s'est dit, dans l'ordre : un lien tel que la brique l'a fait ; sinon les messages hors lien de ces deux parties. */
export function pairItems(tree: Tree, p: Pair): Item[] {
  if (p.link !== undefined) return linkItems(tree, tree.links[p.link]!);
  return tree.messages.filter((m) => m.link === null && sameParties(p, m.sender, m.session)).map((m): Item => ({ kind: "msg", id: messageId(m), at: m.at, message: m }));
}

/** ↓ messages de a à b (du propriétaire à la sous-session, pour un lien : les comptes de la brique), ↑ de b à a, et les résultats. */
export function pairCounts(tree: Tree, p: Pair): { down: number; up: number; res: number } {
  if (p.link !== undefined) {
    const l = tree.links[p.link]!;
    return { down: l.down, up: l.up, res: l.results };
  }
  const said = pairItems(tree, p).flatMap((i) => (i.kind === "msg" ? [i.message] : []));
  return { down: said.filter((m) => m.sender === p.a).length, up: said.filter((m) => m.sender === p.b).length, res: 0 };
}

export const countsText = (c: { down: number; up: number; res: number }) => `↓${c.down} ↑${c.up}` + (c.res ? ` · ${c.res} résultat${c.res > 1 ? "s" : ""}` : "");

/** Combien de temps un message a attendu : « en attente · 3 min » (sans `now`, juste « en attente »), « lu 14:45 par r2 (+15 min) », « lu par r2 ». */
export function waitText(m: TreeMessage, now?: number): string {
  if (m.delivered_at === null) {
    const waited = now === undefined ? 0 : minutes(m.at, now);
    return now === undefined ? "en attente" : `en attente · ${waited} min`;
  }
  const waited = minutes(m.at, m.delivered_at);
  const by = m.run ? ` par r${m.run}` : "";
  return waited >= 2 ? `lu ${hm(m.delivered_at)}${by} (+${waited} min)` : `lu${by}`;
}

/** Un élément de l'échange tel que le panneau le dit : heure, qui → qui, attente, texte exact. */
export interface ItemView { id: string; kind: "msg" | "result"; dir: string; time: string; route: string; wait: string; pending: boolean; hue: string; body: string }
export interface PairView { index: number; total: number; kind: PairKind; title: string; what: string; summary: string; items: ItemView[] }

export function pairView(tree: Tree, pairs: Pair[], index: number, now?: number): PairView | null {
  const p = pairs[index];
  if (!p) return null;
  const who = partiesOf(tree);
  const name = (id: string) => who.get(id)?.name ?? id;
  const child = who.get(p.b);
  const what = p.kind === "link" ? `lien propriétaire → sous-session${child?.title ? ` · « ${child.title} »` : ""}` : p.kind === "director" ? "messages du Directeur" : "échange hors lien";
  const items = pairItems(tree, p).map((i): ItemView => {
    if (i.kind === "result") {
      return { id: i.id, kind: "result", dir: "◇", time: hm(i.at), route: `résultat de ${i.session.name} · run ${i.run.n}`, wait: "", pending: false, hue: roleHue(i.session.role), body: i.run.result };
    }
    const m = i.message;
    const dir = p.kind === "link" ? (m.sender === p.a ? "↓" : "↑") : "→";
    const route = `${m.sender_name}${m.sender_run ? ` · run ${m.sender_run}` : ""} → ${name(m.session)}${m.run ? ` · run ${m.run}` : ""}`;
    const waited = m.delivered_at === null ? waitText(m, now).replace("en attente · ", "en attente depuis ") : minutes(m.at, m.delivered_at) >= 2 ? `lu à ${hm(m.delivered_at)} · attendu ${minutes(m.at, m.delivered_at)} min` : "";
    return { id: i.id, kind: "msg", dir, time: hm(m.at), route, wait: waited, pending: m.delivered_at === null, hue: partyHue(who.get(m.sender)), body: m.body };
  });
  return { index, total: pairs.length, kind: p.kind, title: `${name(p.a)} ⇄ ${name(p.b)}`, what, summary: `${what} · ${countsText(pairCounts(tree, p))}`, items };
}

// ---------------------------------------------------------------- la géométrie de la séquence

/** `colWidth` est la largeur d'une colonne quand la place ne manque pas ; avec une largeur donnée, les colonnes se resserrent jusqu'à
 * `minColWidth` pour tenir, et au-delà le diagramme défile. */
export const GEOMETRY = { colWidth: 168, minColWidth: 124, top: 74, row: 60, left: 52 } as const;
/** Sous cette largeur de l'arbre, le panneau du lien n'est plus à côté du diagramme : c'est une feuille du bas. */
export const BESIDE_MIN = 1000;
const PANEL = 380 + 16;   // le panneau et l'espace qui le sépare du diagramme (.tree dans session.css)
/** La place du diagramme dans un arbre de cette largeur (0 : inconnue, avant la première mesure). */
export const sequenceWidth = (treeWidth: number) => (treeWidth >= BESIDE_MIN ? treeWidth - PANEL : treeWidth);

export interface Column { id: string; name: string; role: string; hue: string; title: string; head: string; x: number }
/** `labelX` : l'étiquette d'un run est à gauche de sa barre, car les étiquettes des flèches partent de sa droite. */
export interface Bar { session: string; n: number; x: number; y1: number; y2: number; open: boolean; label: string; labelX: number }
export interface Arrow {
  id: string; pair: number; kind: "msg" | "result"; from: string; to: string; x1: number; x2: number; y: number;
  label: string; sub: string; side: boolean; hue: string; time: string;
}
export interface Layout { width: number; height: number; colWidth: number; columns: Column[]; bars: Bar[]; arrows: Arrow[] }

const truncate = (s: string, room: number) => (s.length > room ? `${s.slice(0, Math.max(8, room - 1))}…` : s);
const firstLine = (s: string) => s.split("\n", 1)[0] ?? "";

/** La séquence : une colonne par partie (le Directeur, les sessions de l'arbre en profondeur d'abord, puis ceux qui parlent de l'extérieur),
 * une rangée par événement (un message dit, ou le résultat d'un run d'une sous-session) dans l'ordre du temps ; les runs sont des barres
 * d'activation placées par interpolation entre les rangées, la barre d'un run qui tourne est ouverte. `now` (ms) date les attentes ;
 * `width` (px), la place du diagramme : les colonnes se resserrent pour y tenir (voir GEOMETRY). */
export function sequence(tree: Tree, pairs: Pair[], now?: number, width?: number): Layout {
  const { top, row, left } = GEOMETRY;
  const who = partiesOf(tree);
  const ids = [DIRECTOR, ...tree.sessions.map((s) => s.id), ...[...who.values()].filter((p) => p.id !== DIRECTOR && !p.inTree).map((p) => p.id)];
  const fit = width ? Math.floor((width - left - 10) / ids.length) : GEOMETRY.colWidth;
  const colWidth = Math.max(GEOMETRY.minColWidth, Math.min(GEOMETRY.colWidth, fit));
  const cx = (id: string) => left + ids.indexOf(id) * colWidth + colWidth / 2;
  type Event = { at: string; kind: "msg"; m: TreeMessage } | { at: string; kind: "result"; s: TreeNode; r: TreeRun; link: number };
  const results = tree.links.flatMap((l, i) => linkItems(tree, l).flatMap((x): Event[] => (x.kind === "result" ? [{ at: x.at, kind: "result", s: x.session, r: x.run, link: i }] : [])));
  const events: Event[] = [...tree.messages.map((m): Event => ({ at: m.at, kind: "msg", m })), ...results].sort(byTime);
  const ys = events.map((_, i) => top + 20 + i * row);
  const times = events.map((e) => ms(e.at));
  const yAt = (t: number): number => {
    if (!events.length || t <= times[0]!) return top + 6;
    for (let i = 1; i < events.length; i++) {
      if (t > times[i]!) continue;
      const a = times[i - 1]!, b = times[i]!;
      return b === a ? ys[i]! : ys[i - 1]! + ((ys[i]! - ys[i - 1]!) * (t - a)) / (b - a);
    }
    return ys[ys.length - 1]! + row * Math.min(1, (t - times[times.length - 1]!) / 3000);
  };
  const total = left + ids.length * colWidth + 10;
  const height = (ys.length ? ys[ys.length - 1]! : top) + row + 10;

  const columns = ids.map((id): Column => {
    const p = who.get(id)!;
    return { id, name: p.name, role: p.role, hue: partyHue(p), title: p.title, head: truncate(p.title, Math.floor((colWidth - 24) / 6.4)), x: cx(id) };
  });
  const bars = tree.sessions.flatMap((s) =>
    s.runs.map((r): Bar => {
      const y1 = yAt(ms(r.started_at));
      const open = r.ended_at === null;
      return { session: s.id, n: r.n, x: cx(s.id), y1, y2: open ? height - 6 : yAt(ms(r.ended_at!)), open, label: `r${r.n}`, labelX: cx(s.id) - 9 };
    }),
  );
  const arrows = events.map((e, i): Arrow => {
    const from = e.kind === "msg" ? e.m.sender : e.s.id;
    const to = e.kind === "msg" ? e.m.session : e.s.owner;
    const dir = cx(to) > cx(from) ? 1 : -1;
    const x1 = cx(from) + dir * 7, x2 = cx(to) - dir * 8;
    const room = Math.floor((Math.abs(x2 - x1) - 24) / 6.1);   // 24 px laissés à l'arrivée, pour l'étiquette du run qui y est (labelX)
    const text = e.kind === "msg" ? firstLine(e.m.body) : `résultat r${e.r.n} : ${firstLine(e.r.result)}`;
    const sub = e.kind === "msg" ? `${e.m.sender_run ? `r${e.m.sender_run} → ` : ""}${waitText(e.m, now)}` : "";
    const index = e.kind === "msg" ? pairOf(pairs, e.m) : e.link;
    return {
      id: e.kind === "msg" ? messageId(e.m) : resultId(e.s, e.r), pair: index, kind: e.kind, from, to, x1, x2, y: ys[i]!,
      label: truncate(text, room), sub, side: pairs[index]?.kind === "side", hue: partyHue(who.get(from)), time: hm(e.at),
    };
  });
  return { width: total, height, colWidth, columns, bars, arrows };
}
