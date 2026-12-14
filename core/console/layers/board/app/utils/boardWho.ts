// Who stands where on a board's workflow, and what each gate asks, read from what the Board brick drew (`BoardFlow`): the mark of the Director's
// verdict on a gate, the pieces of a gate, who stands on a state, the band above the drawing and what lighting an agent lights. The Director
// is `DIRECTOR` here, where an agent has its id. Without Vue or Nuxt: tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { agentFaceUrl, nameAndTitle, type Voice } from "../../../../app/utils/persona.ts";
import type { BoardFlow, WorkflowState } from "./boards";

/** The Director, in the place of an agent's id. */
export const DIRECTOR = "dir";

export type FlowOption = { label: string; green: boolean };
export type FlowVerdict = { label: string; same: string; options: FlowOption[] };
export type FlowPiece = { kind: "artifact" | "demand" | "children" | "tested"; label: string; form: string };
export type FlowPerson = { agent: string; kind: "post" | "recruit" };
export type FlowFace = { agent: string; kind: "director" | "post" | "recruit"; n: number };
export type FlowBand = { board: { agent: string; posts: ("steward" | "watch")[] }[]; states: FlowFace[]; unplaced: string[] };

const asks = (s: WorkflowState) => s.entry.filter((n) => n.kind === "decision");

/** The state whose box carries the gate of `state` (its exit): the nearest forward source of `state` strictly before it on the path of `type` (`""`: the order of the board); itself when none leads to it (the birth state);
 *  `""` off the path of the type. */
function flowHost(flow: BoardFlow, state: string, type: string): string {
  if (type && !flow.types.find((t) => t.id === type)?.states.includes(state)) return "";
  const order = type ? flow.types.find((t) => t.id === type)?.states ?? [] : flow.states.map((s) => s.id);
  const at = order.indexOf(state);
  const from = flow.edges.filter((e) => e.target === state && !e.back && (!type || e.types.includes(type))).map((e) => order.indexOf(e.source)).filter((i) => i >= 0 && i < at);
  return from.length ? order[Math.max(...from)]! : state;
}

/** The states whose gate a box carries, in the board's order. */
export const flowExits = (flow: BoardFlow, host: string, type: string) => flow.states.filter((s) => s.entry.length && flowHost(flow, s.id, type) === host);

/** The verdicts a gate asks, for the card type chosen (`""`: every type, no way chosen, each gate that asks one carries it in full). With a type, a gate that asks
 *  again the verdict of an earlier one on its path says which (`same`, that state's label); one off the path asks none. */
export function flowVerdicts(flow: BoardFlow, state: string, type: string): FlowVerdict[] {
  const at = flow.states.find((s) => s.id === state);
  const options = (label: string) => asks(at ?? ({ entry: [] } as unknown as WorkflowState)).find((n) => n.label === label)?.options ?? [];
  if (!type) return asks(at ?? ({ entry: [] } as unknown as WorkflowState)).map((n) => ({ label: n.label, same: "", options: n.options }));
  const label = (id: string) => flow.states.find((s) => s.id === id)?.label ?? id;
  return (flow.types.find((t) => t.id === type)?.verdicts ?? []).filter((v) => v.state === state).map((v) => ({ label: v.label, same: v.same_as ? label(flowHost(flow, v.same_as, type)) : "", options: options(v.label) }));
}

/** What a gate takes besides the Director's verdict: a piece per artifact (its form says its icon), one per type the Director may demand, the sub-cards, the tests. */
export function flowPieces(s: WorkflowState): FlowPiece[] {
  return s.entry.flatMap((n): FlowPiece[] => {
    if (n.kind === "artifact") return [{ kind: "artifact", label: n.label, form: n.form }];
    if (n.kind === "demanded") return n.demandable.map((label, i) => ({ kind: "demand", label, form: n.forms[i] ?? "" }));
    return n.kind === "decision" ? [] : [{ kind: n.kind, label: n.label, form: "" }];
  });
}

/** Who stands on a state: its Stage Steward (a post), then the recruits the file names there. */
export function flowWho(s: WorkflowState): FlowPerson[] {
  return [...(s.steward ? [{ agent: s.steward, kind: "post" as const }] : []), ...s.recruits.map((agent) => ({ agent, kind: "recruit" as const }))];
}

/** The band: the posts of the whole board (the Board Steward, the watch's), once each; whoever stands on a state, the Director first, with how many states each stands on; the recruits placed nowhere. */
export function flowBand(flow: BoardFlow): FlowBand {
  const board: FlowBand["board"] = [];
  for (const [agent, post] of [[flow.steward, "steward"], [flow.watch?.agent ?? "", "watch"]] as const) {
    if (!agent) continue;
    const found = board.find((b) => b.agent === agent);
    if (found) found.posts.push(post);
    else board.push({ agent, posts: [post] });
  }
  const states: FlowFace[] = [];
  const gates = flowLit(flow, DIRECTOR)!.size;
  if (gates) states.push({ agent: DIRECTOR, kind: "director", n: gates });
  for (const s of flow.states) {
    for (const p of flowWho(s)) {
      const found = states.find((f) => f.agent === p.agent);
      if (found) found.n++;
      else states.push({ agent: p.agent, kind: p.kind, n: 1 });
    }
  }
  return { board, states, unplaced: flow.unplaced };
}

/** The states lit when `who` is: the ones it stands on, the Director's the boxes where he gives a verdict (those that carry a gate asking one); null (nobody lit) lights all. */
export function flowLit(flow: BoardFlow, who: string, type = ""): Set<string> | null {
  if (!who) return null;
  if (who === DIRECTOR) return new Set(flow.states.filter((s) => flowVerdicts(flow, s.id, type).length).map((s) => flowHost(flow, s.id, type)).filter(Boolean));
  return new Set(flow.states.filter((s) => flowWho(s).some((p) => p.agent === who)).map((s) => s.id));
}

/** Who an agent is on the drawing: its name and its image, from the workflow's one table of them; the Director's is the console's. */
export function flowVoice(flow: BoardFlow, agent: string, director: Voice): Voice {
  if (agent === DIRECTOR) return director;
  const a = flow.agents.find((x) => x.agent === agent);
  return { name: a?.agent_name ?? agent, face: a?.has_face ? agentFaceUrl(agent) : null };
}

/** What an agent is called on the drawing where a person reads it, in a bubble or an accessible name: « name, title »; the name alone when its file writes no title; the Director's name. */
export function flowNamed(flow: BoardFlow, agent: string, director: Voice, tongue: Pick<Tongue, "t">): string {
  const name = flowVoice(flow, agent, director).name;
  return agent === DIRECTOR ? name : nameAndTitle({ name, title: flow.agents.find((x) => x.agent === agent)?.title }, "tip", tongue);
}

const need = (p: FlowPiece, { t }: Pick<Tongue, "t">) =>
  p.kind === "demand" ? t("board.flow.piece.demand", { label: p.label }) : p.kind === "children" ? t("board.flow.piece.children") : p.kind === "tested" ? t("board.flow.piece.tested") : p.label;

/** What the Director hears of the gate of a state, without a click: its words for the verdict, for each piece and for each person. */
export function flowAria(flow: BoardFlow, s: WorkflowState, type: string, director: Voice, { t }: Pick<Tongue, "t">): string {
  const pieces = flowPieces(s).map((p) => need(p, { t }));
  const say = (v: FlowVerdict) => (v.same ? t("board.flow.who.same", { state: v.same }) : t("board.flow.who.verdict", { verdict: v.label }));
  const verdicts = flowVerdicts(flow, s.id, type).map(say);
  const exits = flowExits(flow, s.id, type);
  const gives = exits.flatMap((x) => flowVerdicts(flow, x.id, type)).map(say);
  const leave = exits.filter((x) => x.id !== s.id).map((x) => t("board.flow.exitAria", { state: x.label, needs: [...flowVerdicts(flow, x.id, type).map(say), ...flowPieces(x).map((p) => need(p, { t }))].join(", ") }));
  const who = [...gives, ...flowWho(s).map((p) => (p.kind === "post" ? t("board.flow.who.post", { name: flowNamed(flow, p.agent, director, { t }) }) : t("board.flow.who.recruit", { name: flowNamed(flow, p.agent, director, { t }) })))];
  return [s.label, ...(pieces.length || verdicts.length ? [t("board.flow.entryAria", { needs: [...verdicts, ...pieces].join(", ") })] : []), ...leave, ...(who.length ? [t("board.flow.whoAria", { who: who.join(", ") })] : [])].join(". ");
}

export type FlowPresence = { level: "state" | "type" | "board"; agent: string; kind: "director" | "post" | "recruit" | "handler" | "steward"; types: string[]; verdicts: FlowVerdict[] };

/** Who steps in on a state, by the level they step in at: on the state itself (its Stage Steward, its recruits, then the Director where it asks a verdict), through its type (the handler of
 *  each type whose path crosses it, with those types), on the whole board (its Board Steward, the watch's if another). `type`: the card type chosen, for the Director's verdict. */
export function flowPresence(flow: BoardFlow, s: WorkflowState, type: string): FlowPresence[] {
  const verdicts = flowExits(flow, s.id, type).flatMap((x) => flowVerdicts(flow, x.id, type));
  const handlers = flow.types.filter((t) => t.handler && t.states.includes(s.id)).reduce((by, t) => by.set(t.handler, [...(by.get(t.handler) ?? []), t.id]), new Map<string, string[]>());
  return [
    ...flowWho(s).map((p) => ({ level: "state" as const, agent: p.agent, kind: p.kind, types: [], verdicts: [] })),
    ...(verdicts.length ? [{ level: "state" as const, agent: DIRECTOR, kind: "director" as const, types: [], verdicts }] : []),
    ...[...handlers].map(([agent, types]) => ({ level: "type" as const, agent, kind: "handler" as const, types, verdicts: [] })),
    ...flowBand(flow).board.map((b) => ({ level: "board" as const, agent: b.agent, kind: "steward" as const, types: [], verdicts: [] })),
  ];
}

export type FlowGateRow = { kind: "decision" | "artifact" | "demand" | "children" | "tested"; label: string; form: string; same: string; option: string; judges: string[]; code: string };
export type FlowGateGroup = { hand: "director" | "handler" | "children"; rows: FlowGateRow[] };

/** What it takes to enter a state, by whose hand it is (the Director's, the handler's, the sub-cards'), a row per condition: the verdict (with the green option that opens it, what it judges and, on a type's path, the gate it
 *  only asks again), what the Director may demand, the pieces, the sub-cards, the tests; each with the line of the file that asks it. */
export function flowGate(flow: BoardFlow, s: WorkflowState, type: string): FlowGateGroup[] {
  const verdicts = flowVerdicts(flow, s.id, type);
  const rows: [FlowGateGroup["hand"], FlowGateRow][] = s.entry.flatMap((n): [FlowGateGroup["hand"], FlowGateRow][] => {
    const row = { form: "", same: "", option: "", judges: [] as string[] };
    if (n.kind === "decision") return [["director", { ...row, kind: "decision", label: n.label, same: verdicts.find((v) => v.label === n.label)?.same ?? "", option: n.options.find((o) => o.green)?.label ?? "", judges: n.judges, code: `when : decision = "${n.id}"` }]];
    if (n.kind === "artifact") return [["handler", { ...row, kind: "artifact", label: n.label, form: n.form, code: `when : artifact = "${n.id}"` }]];
    if (n.kind === "demanded") return [["director", { ...row, kind: "demand", label: n.demandable.join(", "), form: n.forms[0] ?? "", code: `demandable = [${n.ids.map((i) => `"${i}"`).join(", ")}]` }]];
    if (n.kind === "children") return [["children", { ...row, kind: "children", label: "", code: 'when : children = "ended"' }]];
    return [["handler", { ...row, kind: "tested", label: "", code: "when : tested = true" }]];
  });
  return (["director", "handler", "children"] as const).flatMap((hand) => { const own = rows.filter(([h]) => h === hand).map(([, r]) => r); return own.length ? [{ hand, rows: own }] : []; });
}

/** An agent of the drawing as a persona (its id, its name, whether it has a face), for a face drawn before any conversation says it; null when the drawing does not cite it. */
export function flowPersona(flow: BoardFlow | null, agent: string): { id: string; name: string; has_face: boolean } | null {
  const a = flow?.agents.find((x) => x.agent === agent);
  return a ? { id: a.agent, name: a.agent_name, has_face: a.has_face } : null;
}
