// Les phrases des portes et de « À toi », composées depuis les faits de `utils/releases.ts` et les libellés de `labels.ts`.
import { L } from "./labels.ts";
import { estCost, type Gate, type ReleaseState, type Waiting, type Release } from "./releases.ts";

const G = L.releases.gateLine;
export const fmtNum = (n: number) => n.toLocaleString("fr-FR", { maximumFractionDigits: 1 });

export function gateLine(g: Gate, s: ReleaseState, version: string): string {
  // Une porte lue au cœur : ses compteurs « fait/total » et ce qui attend, la raison complète est en infobulle.
  if (g.live) return g.status === "locked" ? G.liveLocked : [g.b ? `${g.a}/${g.b}` : "", g.waiting ? G.liveWaiting(g.waiting) : ""].filter(Boolean).join(" · ") || G.liveNone;
  const locked = g.status === "locked";
  switch (g.id) {
    case "scope": return G.scope(s.scope.frozen, g.a, g.b, fmtNum(estCost(s)));
    case "grill": return locked ? G.grillLocked : g.a ? G.grillOpen(g.a) : G.grillDone(g.b);
    case "build": return locked ? G.buildLocked : G.build(g.a, g.b, g.waiting ?? 0);
    case "review": return locked ? G.reviewLocked : g.status === "done" ? G.reviewDone : G.review(g.a);
    case "straighten": return locked ? G.straightenLocked : G.straighten(g.a, g.b);
    case "ci": return locked ? G.ciLocked : g.status === "done" ? G.ciDone(g.a) : g.a ? G.ciRed(g.b) : G.ciIdle;
    case "notes": return locked ? G.notesLocked : G.notes(g.a, g.b);
    case "ship": return g.status === "done" ? G.shipDone : g.status === "you" ? G.shipReady : G.shipWaiting;
    case "publish": return locked ? G.publishLocked : g.status === "done" ? G.publishDone(version) : g.status === "active" ? G.publishRun(g.a + 1, g.b) : G.publishTodo;
    case "postmortem": return g.status === "done" ? G.postmortemDone : G.postmortem(g.a);
  }
}

export function waitingText(w: Waiting, r: Release): string {
  const T = L.releases.waiting, s = r.state;
  switch (w.kind) {
    case "scope": return T.scope(s.scope.tickets.filter((t) => t.in).length, fmtNum(estCost(s)), r.budget.usd);
    case "grill": return s.grill.find((q) => q.id === w.ref)?.text ?? "";
    case "card": { const c = s.cards.find((x) => x.id === w.ref); return c ? T.card(!!c.blocker, c.title) : ""; }
    case "review": return T.review(w.n ?? 0);
    case "ship": return T.ship;
    case "publish": return T.publish;
    case "postmortem": return T.postmortem;
    case "gate": return `${w.n ? `${w.n} · ` : ""}${w.reason ?? ""}`.trim() || L.releases.gateName[w.gate] || "";
  }
}
