// Les releases lues au cœur (contract-guildery/releases.ts) mises à la forme du modèle local de la console (utils/releases.ts).
// Pures, sans Nuxt : testées par releaseLive.test.ts. Ce que le cœur ne dit pas reste vide ou neutre, jamais inventé ; l'écran le sait par
// `release.live` (lecture seule, pas de tailles, pas de budget).
import type { CheckView, GateView, ReleaseDetailView, ReleaseRowView } from "../../contract-guildery/releases.ts";
import { LATER, type Bullet, type CardStep, type Check, type CiRound, type Finding, type Gate, type GrillQuestion, type Release, type ReleaseCard, type ReleaseState, type Ticket } from "./releases.ts";

const noPublish = () => ({ running: false, done: false, steps: [] });

export const blankState = (): ReleaseState => ({
  scope: { frozen: false, direction: "", objectives: [], tickets: [] }, cards: [], grill: [], grillAt: 0, findings: [], findingAt: 0, checks: [],
  ci: { rounds: [], max: 3, script: [] }, bullets: [], merged: false, publish: noPublish(), postmortem: { closed: false, lessons: {} }, incidents: [],
});

export const liveGate = (g: GateView): Gate => ({ id: g.id, status: g.status, progress: g.progress, a: g.done, b: g.total, ...(g.waiting ? { waiting: g.waiting } : {}), ...(g.reason ? { reason: g.reason } : {}), live: true });

// Une ligne de la liste : le détail n'est pas chargé (état vide), les portes sont celles du cœur.
export function rowToRelease(row: ReleaseRowView, now: Date): Release {
  const running = row.status === "running";
  return {
    id: row.id, type: row.type ?? "patch", title: row.title, budget: row.budget ?? { usd: 0, days: 0 }, spent: row.spentUsd ?? 0,
    version: row.version, ...(row.status === "shipped" ? { merged: true } : {}), ...(row.provisional ? { provisional: true } : {}),
    ...(running ? { startedAt: row.openedAt ?? now.toISOString() } : {}),
    state: blankState(),
    live: { kind: row.kind, gates: row.gates.map(liveGate), waiting: row.waiting, unavailable: [] },
  };
}

const short = (s: string | undefined) => (s ? s.slice(0, 7) : "");
const picks = (labels: string[] | undefined, prefix: string) => labels?.find((l) => l.startsWith(prefix))?.slice(prefix.length);

// Le détail d'une release : ce que les écrans lisent (scope, grill, build, revue, contrôles, CI). Les contrôles de la Livraison et les notes
// restent dans `live.detail`, les écrans les lisent tels quels.
export function detailToState(d: ReleaseDetailView): ReleaseState {
  const s = blankState();
  const sc = d.scope;
  const titleOf = new Map((sc?.tickets ?? []).map((t) => [t.n, t.title]));
  if (sc) {
    s.scope = {
      frozen: !!sc.agreedAt, ...(sc.agreedAt ? { frozenAt: sc.agreedAt.slice(0, 10) } : {}), direction: sc.direction,
      objectives: [{ id: "o1", label: "Issues du jalon" }],
      tickets: sc.tickets.map((t): Ticket => ({ n: t.n, title: t.title, dept: t.dept ?? "—", obj: "o1", size: "M", src: t.type ?? "issue", in: true })),
    };
  }
  s.grill = (d.grill?.questions ?? []).map((q): GrillQuestion => {
    const label = (key: string) => q.options.find((o) => o.key === key)?.label ?? key;
    return {
      id: q.id, text: q.question, high: q.high, why: q.context ?? "", tickets: (q.refs ?? []).map((n) => ({ n, title: titleOf.get(n) ?? `#${n}` })),
      options: q.options.map((o) => ({ label: o.label, effect: o.effect })),
      ...(q.recommendation ? { rec: { label: label(q.recommendation.key), by: q.owner ?? "", why: q.recommendation.text } } : {}),
      answer: q.answer ? (q.answer.key === "later" ? LATER : label(q.answer.key)) : null,
      thread: q.thread.map((t) => ({ text: `${t.from} : ${t.text}` })), pool: [],
    };
  });
  s.findings = (d.review?.findings ?? []).map((f): Finding => ({
    id: f.id, sev: f.severity, title: f.title, context: [f.detail, ...(f.recommendation ? [`Recommandation : ${f.recommendation}`] : [])], file: f.dimension, diff: [],
    evidence: f.evidence, suggestions: f.proposal ? [{ id: "p", label: f.proposal, effect: f.effort ? `Effort : ${f.effort}` : "", patch: [] }] : [],
    verdict: f.answer?.verdict ?? null, chosen: null,
  }));
  s.cards = (d.build?.pulls ?? []).filter((p) => p.state !== "closed").map((p): ReleaseCard => ({
    id: String(p.n), title: p.title, dept: picks(p.labels, "dept:") ?? "", step: (p.state === "merged" ? "delivered" : p.state === "draft" ? "building" : "review") as CardStep, pr: p.n, issue: p.n, sinceMin: 0,
  }));
  s.checks = (d.straighten?.checks ?? []).map((c: CheckView): Check => ({ id: c.id, title: c.label, detail: c.detail ?? "", ok: c.level === "ok" || c.level === "info" }));
  s.ci.rounds = (d.ci?.runs ?? []).filter((r) => r.state !== "pending").map((r): CiRound => ({ result: r.state === "pass" ? "green" : "red", head: short(r.sha), duration: "" })).reverse();
  s.bullets = (d.notes ?? []).map((c): Bullet => ({ id: c.id, text: c.label, pr: null, verdict: c.level === "ok" ? "ok" : null }));
  s.merged = d.row.status === "shipped";
  return s;
}
