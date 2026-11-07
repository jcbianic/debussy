// La fiche d'une PR de la release (contract-guildery/releases.ts, ReleasePullDetailView) mise en forme pour la page. Pure, sans Nuxt :
// testée par pullView.test.ts. Les textes de raison et les durées sont rendus ICI, d'après les horodatages ISO bruts de la passerelle et
// `reasonKey`/`reasonArgs`, avec les libellés de la v1 (bridge/console/app.js : prStage, pullDayhm, pullDur, pullAgo).
import type { PullStage, ReleasePullDetailView } from "../../contract-guildery/releases.ts";
import { isMediaPath } from "../../contract-guildery/media.ts";

// ── horodatages, comme la v1 (app.js l. 121-130), l'instant `now` étant passé pour que ce soit testable ──
const when = (iso: unknown): Date | undefined => { if (typeof iso !== "string" || !iso) return undefined; const d = new Date(iso); return Number.isNaN(d.getTime()) ? undefined : d; };
const PARIS = "Europe/Paris";
const hm = (d: Date) => d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: PARIS });
const dayKey = (d: Date) => d.toLocaleDateString("fr-FR", { timeZone: PARIS });
/** « 14:05 » aujourd'hui, sinon « sam. 31 14:05 » (jour de Paris). */
export function pullDayhm(iso: unknown, now: number): string {
  const d = when(iso); if (!d) return "";
  return dayKey(d) === dayKey(new Date(now)) ? hm(d) : d.toLocaleString("fr-FR", { weekday: "short", day: "numeric", hour: "2-digit", minute: "2-digit", timeZone: PARIS });
}
/** « 12 min », « 2 h 05 » : la durée écoulée depuis `iso`. */
export function pullDur(iso: unknown, now: number): string {
  const d = when(iso); if (!d) return "";
  const m = Math.round((now - d.getTime()) / 60000);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}`;
}
/** « à l'instant », « il y a 5 min », « il y a 3 h », « il y a 2 j ». */
export function pullAgo(iso: unknown, now: number): string {
  const d = when(iso); if (!d) return "";
  const m = Math.round((now - d.getTime()) / 60000);
  return m < 1 ? "à l'instant" : m < 60 ? `il y a ${m} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`;
}

// ── étape et raison (prStage de la v1) ──
export const STAGE_LABEL: Record<PullStage, string> = { merged: "Intégrée", building: "Sur scène", review: "Revue Guildery", fixes: "Corrections", proving: "Preuve", ready: "Pour toi", mergeq: "File de merge" };
export const stageLabel = (s: string): string => STAGE_LABEL[s as PullStage] ?? s;

type Args = Record<string, unknown>;
const REASONS: Record<string, (a: Args, now: number) => string> = {
  merged: (a, n) => `intégrée ${pullDayhm(a.at, n)}`.trim(),
  worker_running: (a, n) => `musicien au travail depuis ${pullDur(a.since, n)}`.trim(),
  review_running: (a, n) => `revue en cours depuis ${pullDur(a.since, n)}`.trim(),
  draft: () => "brouillon",
  approved: (a, n) => `approuvée le ${pullDayhm(a.at, n)} : attend ci-fast vert puis le merge`,
  director_feedback: (a, n) => `tes retours du ${pullDayhm(a.at, n)}`,
  never_reviewed: () => "jamais revue par la Guildery",
  commits_unreviewed: (a, n) => `commits poussés ${pullAgo(a.at, n)}, pas encore revus`,
  base_blocked: (a) => `bloquée par la base, ${typeof a.wait === "string" && a.wait ? "attend " + a.wait : "attend un correctif"}`,
  fixes_requested: (a, n) => `revue du ${pullDayhm(a.at, n)} : corrections demandées`,
  demo_running: (a, n) => `démo en cours depuis ${pullDur(a.since, n)}`.trim(),
  demo_due: () => "revue OK, démo à faire",
  review_ok: (a, n) => `revue OK ${pullAgo(a.at, n)}`.trim(),
};
/** La raison de l'étape, en français, d'après sa clé ; une clé inconnue (passerelle plus récente) s'affiche telle quelle plutôt que d'être inventée. */
export const reasonText = (key: string, args: Args | undefined, now: number): string => (REASONS[key] ? REASONS[key]!(args ?? {}, now) : key);

// ── démos : un lien seulement si le chemin passe la liste blanche (la route de médias le refait) ──
export const mediaUrl = (path: string): string | undefined => (isMediaPath(path) ? `/api/review/media?path=${encodeURIComponent(path)}` : undefined);
export const demoName = (path: string): string => path.slice(path.lastIndexOf("/") + 1);

const GITHUB = "https://github.com/";
export const ghLink = (u: string | undefined): string | undefined => (u && u.startsWith(GITHUB) ? u : undefined);
/** L'issue liée sur GitHub, déduite de l'URL de la PR (même dépôt) ; pas d'URL GitHub, pas de lien. */
export function issueUrl(prUrl: string | undefined, n: number): string | undefined {
  const m = prUrl && /^(https:\/\/github\.com\/[^/]+\/[^/]+)\/pull\/\d+/.exec(prUrl);
  return m ? `${m[1]}/issues/${n}` : undefined;
}
export function pullUrl(prUrl: string | undefined, n: number): string | undefined {
  const m = prUrl && /^(https:\/\/github\.com\/[^/]+\/[^/]+)\/pull\/\d+/.exec(prUrl);
  return m ? `${m[1]}/pull/${n}` : undefined;
}

// ── l'ordre et la présence des sections ──
export type PullSection = "head" | "ci" | "issues" | "why" | "tldr" | "review" | "verdict" | "sessions" | "demos" | "stack" | "diff";
/** Les sections à montrer, dans l'ordre. `head` et `tldr` (qui dit « pas de TL;DR ») sont toujours là ; le reste seulement quand la
 *  passerelle l'a. `diff` est toujours proposé (il se charge à la demande et dit 404 si le checkout ne l'a plus) ; `unavailable` n'efface rien :
 *  il ne sert qu'à dire que l'écriture (verdict, preuve) n'est pas encore servie (`readOnly`). */
export function pullSections(d: ReleasePullDetailView): { sections: PullSection[]; readOnly: boolean } {
  const s: PullSection[] = ["head"];
  if (d.ci) s.push("ci");
  if (d.stackedOn !== undefined) s.push("stack");
  if (d.pull.issues?.length) s.push("issues");
  if (d.pull.issues?.length || d.whyIssues?.length) s.push("why");
  s.push("tldr");
  if (d.review) s.push("review");
  if (d.verdict) s.push("verdict");
  if (d.sessions.length) s.push("sessions");
  if (d.demos?.some((x) => mediaUrl(x.path))) s.push("demos");
  s.push("diff");
  return { sections: s, readOnly: d.unavailable.includes("commands") };
}
