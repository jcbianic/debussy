// Who stands where on a board's workflow, and what each gate asks, read from what the Board brick drew (`BoardFlow`): the mark of the Director's
// verdict on a gate, the pieces of a gate, who stands on a state, the band above the drawing and what lighting an agent lights. The Director
// is `DIRECTOR` here, where an agent has its id. Without Vue or Nuxt: tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import { agentFaceUrl, type Voice } from "../../../../app/utils/persona.ts";
import type { BoardFlow, WorkflowState } from "./boards";

/** The Director, in the place of an agent's id. */
export const DIRECTOR = "dir";

export type FlowVerdict = { label: string; same: string };
export type FlowPiece = { kind: "artifact" | "demand" | "children" | "tested"; label: string; form: string };
export type FlowPerson = { agent: string; kind: "post" | "recruit" };
export type FlowFace = { agent: string; kind: "director" | "post" | "recruit"; n: number };
export type FlowBand = { board: { agent: string; posts: ("steward" | "watch")[] }[]; states: FlowFace[]; unplaced: string[] };

const asks = (s: WorkflowState) => s.entry.filter((n) => n.kind === "decision");

/** The verdicts a gate asks, for the card type chosen (`""`: every type, no way chosen, each gate that asks one carries it in full). With a type, a gate that asks
 *  again the verdict of an earlier one on its path says which (`same`, that state's label); one off the path asks none. */
export function flowVerdicts(flow: BoardFlow, state: string, type: string): FlowVerdict[] {
  if (!type) return asks(flow.states.find((s) => s.id === state) ?? { entry: [] } as unknown as WorkflowState).map((n) => ({ label: n.label, same: "" }));
  const label = (id: string) => flow.states.find((s) => s.id === id)?.label ?? id;
  return (flow.types.find((t) => t.id === type)?.verdicts ?? []).filter((v) => v.state === state).map((v) => ({ label: v.label, same: v.same_as ? label(v.same_as) : "" }));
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
  const gates = flow.states.filter((s) => asks(s).length).length;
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

/** The states lit when `who` is: the ones it stands on, the Director's the gates that ask a verdict; null (nobody lit) lights all. */
export function flowLit(flow: BoardFlow, who: string): Set<string> | null {
  if (!who) return null;
  const on = (s: WorkflowState) => (who === DIRECTOR ? asks(s).length > 0 : flowWho(s).some((p) => p.agent === who));
  return new Set(flow.states.filter(on).map((s) => s.id));
}

/** Who an agent is on the drawing: its name and its image, from the workflow's one table of them; the Director's is the console's. */
export function flowVoice(flow: BoardFlow, agent: string, director: Voice): Voice {
  if (agent === DIRECTOR) return director;
  const a = flow.agents.find((x) => x.agent === agent);
  return { name: a?.agent_name ?? agent, face: a?.has_face ? agentFaceUrl(agent) : null };
}

const need = (p: FlowPiece, { t }: Pick<Tongue, "t">) =>
  p.kind === "demand" ? t("board.flow.piece.demand", { label: p.label }) : p.kind === "children" ? t("board.flow.piece.children") : p.kind === "tested" ? t("board.flow.piece.tested") : p.label;

/** What the Director hears of the gate of a state, without a click: its words for the verdict, for each piece and for each person. */
export function flowAria(flow: BoardFlow, s: WorkflowState, type: string, director: Voice, { t }: Pick<Tongue, "t">): string {
  const pieces = flowPieces(s).map((p) => need(p, { t }));
  const verdicts = flowVerdicts(flow, s.id, type).map((v) => (v.same ? t("board.flow.who.same", { state: v.same }) : t("board.flow.who.verdict", { verdict: v.label })));
  const who = [...verdicts, ...flowWho(s).map((p) => (p.kind === "post" ? t("board.flow.who.post", { name: flowVoice(flow, p.agent, director).name }) : t("board.flow.who.recruit", { name: flowVoice(flow, p.agent, director).name })))];
  return [s.label, ...(pieces.length || verdicts.length ? [t("board.flow.entryAria", { needs: [...verdicts.map((v) => v), ...pieces].join(", ") })] : []), ...(who.length ? [t("board.flow.whoAria", { who: who.join(", ") })] : [])].join(". ");
}

export type FlowPresence = { level: "state" | "type" | "board"; agent: string; kind: "director" | "post" | "recruit" | "handler" | "steward"; types: string[]; verdicts: FlowVerdict[] };

/** Who steps in on a state, by the level they step in at: on the state itself (the Director where it asks a verdict, its Stage Steward, its recruits), through its type (the handler of
 *  each type whose path crosses it, with those types), on the whole board (its Board Steward, the watch's if another). `type`: the card type chosen, for the Director's verdict. */
export function flowPresence(flow: BoardFlow, s: WorkflowState, type: string): FlowPresence[] {
  const verdicts = flowVerdicts(flow, s.id, type);
  const handlers = flow.types.filter((t) => t.handler && t.states.includes(s.id)).reduce((by, t) => by.set(t.handler, [...(by.get(t.handler) ?? []), t.id]), new Map<string, string[]>());
  return [
    ...(verdicts.length ? [{ level: "state" as const, agent: DIRECTOR, kind: "director" as const, types: [], verdicts }] : []),
    ...flowWho(s).map((p) => ({ level: "state" as const, agent: p.agent, kind: p.kind, types: [], verdicts: [] })),
    ...[...handlers].map(([agent, types]) => ({ level: "type" as const, agent, kind: "handler" as const, types, verdicts: [] })),
    ...flowBand(flow).board.map((b) => ({ level: "board" as const, agent: b.agent, kind: "steward" as const, types: [], verdicts: [] })),
  ];
}
