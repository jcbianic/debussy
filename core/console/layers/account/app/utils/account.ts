// The account's pure model in the console: the shapes the gateway returns (GET /account, POST /account/login, the quota and its
// history) and what is said of them. The quota's history, its buckets and where a window started again are the brick's; this only
// words and draws them. Without Vue or Nuxt; tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Destination } from "~/utils/keys";
import type { Tone } from "~/utils/tone";
import { ago, dayTime, shortTime } from "../../../../app/utils/format.ts";

/** The Claude Code account the sessions run under; `login`: a login under way, waiting for its code. */
export type Account = Schemas["Account"];
/** A login under way: the address where the person signs in. */
export type AccountLogin = Schemas["Login"];
/** The account the instance expects, against the one Claude Code was last seen logged in to (`differs`: another one). */
export type AccountExpected = Schemas["Expected"];

const PLANS: Record<string, string> = { pro: "Claude Pro", max: "Claude Max", team: "Claude Team", enterprise: "Claude Enterprise" };
const PROVIDERS: Record<string, string> = { firstParty: "Anthropic", bedrock: "Amazon Bedrock", vertex: "Google Vertex AI", foundry: "Microsoft Foundry" };

export interface Fact { label: string; value: string; mono?: boolean }

/** The account's page: its link at the foot of the sidebar, and a place to go (g c, « compte »). */
export const ACCOUNT_PAGE = { to: "/account", label: "Compte", icon: "i-lucide-user-round", keys: ["g c"] } as const satisfies Destination;

/** What the account says in one pill: logged in (as whom), or not, which stops the sessions; to another account than the one the
 * instance expects, a warning. */
export function accountVerdict(a: Account): { tone: Tone; text: string } {
  if (!a.logged_in) return { tone: "bad", text: "Non connecté" };
  if (a.expected.differs) return { tone: "warn", text: `Connecté : ${a.email}, attendu : ${a.expected.email}` };
  return { tone: "ok", text: a.email ? `Connecté : ${a.email}` : "Connecté" };
}

/** The warning, in words, when Claude Code is logged in to another account than the one the instance expects; "" when it is not. */
export function accountExpectedSaid(e: AccountExpected): string {
  if (!e.differs) return "";
  return `Claude Code est connecté à ${e.seen}, mais cette instance attend ${e.email} : les sessions consomment le quota de ${e.seen}.`;
}

/** The facts of a logged-in account, in the order they are read; what Claude Code does not say is left out. */
export function accountFacts(a: Account): Fact[] {
  const facts: Fact[] = [
    { label: "Email", value: a.email },
    { label: "Organisation", value: a.organization },
    { label: "Offre", value: PLANS[a.plan] ?? a.plan },
    { label: "Fournisseur", value: PROVIDERS[a.provider] ?? a.provider },
    { label: "Méthode", value: a.method, mono: true },
    { label: "Expire", value: a.expires_at, mono: true },
  ];
  return facts.filter((f) => f.value !== "");
}

/** The account's quota as Debussy last read it (GET /account/quota): the newest reading, a run's or the probe's, and how fresh. */
export type AccountQuota = Schemas["Quota"];
export type AccountQuotaWindow = Schemas["QuotaWindow"];

const WINDOW_SHORT: Record<string, string> = { five_hour: "5 h", seven_day: "7 j", seven_day_opus: "7 j Opus", seven_day_sonnet: "7 j Sonnet" };
const WINDOW_LABELS: Record<string, string> = { five_hour: "5 heures", seven_day: "7 jours", seven_day_opus: "7 jours, Opus", seven_day_sonnet: "7 jours, Sonnet" };

/** A window in a few characters (the header), and in words (the page); an unknown kind as Claude Code names it. */
export const quotaShort = (w: AccountQuotaWindow) => WINDOW_SHORT[w.kind] ?? w.kind;
export const quotaLabel = (w: AccountQuotaWindow) => WINDOW_LABELS[w.kind] ?? w.kind;

/** The share used, « 77 % »; a window that started again since it was read is not known: « — ». */
export const quotaPct = (w: AccountQuotaWindow) => (w.reset ? "—" : `${Math.round(w.used * 100)} %`);

/** A window's level: refused by Claude Code or at 90 % and over, bad; warned or at 75 % and over, warn; one that started again since,
 * neutral; else ok. */
export function quotaTone(w: AccountQuotaWindow): Tone {
  if (w.reset) return "neutral";
  if (w.status === "rejected" || w.used >= 0.9) return "bad";
  if (w.status === "allowed_warning" || w.used >= 0.75) return "warn";
  return "ok";
}

/** The quota's level: its worst window's (neutral when there is none). */
export function quotaLevel(q: AccountQuota | null | undefined): Tone {
  const order: Tone[] = ["bad", "warn", "ok", "neutral"];
  const tones = (q?.reading?.windows ?? []).map(quotaTone);
  return order.find((t) => tones.includes(t)) ?? "neutral";
}

/** Who read it and when, in words: « lu il y a 12 min par la session alpha », « … par la sonde »; and whether it is stale. */
export function quotaSeen(q: AccountQuota, now: number = Date.now()): string {
  const r = q.reading;
  if (!r) return "jamais lu : aucune session n'a tourné, et la sonde n'a rien dit";
  const by = r.source === "run" ? `par la session ${r.session_name}` : "par la sonde";
  return `lu ${ago(r.seen_at, now)} ${by}${q.fresh ? "" : " (périmé)"}`;
}

/** When a window starts again, in words: « repart dans 4 h », « repart le 12/11 08:00 (UTC) » past a day; « — » when not said. */
export function quotaResets(w: AccountQuotaWindow, now: number = Date.now()): string {
  const t = Date.parse(w.resets_at);
  if (Number.isNaN(t)) return "—";
  if (t <= now) return "est reparti";
  const h = (t - now) / 3_600_000;
  return h < 24 ? `repart dans ${h < 1 ? `${Math.max(1, Math.round(h * 60))} min` : `${Math.round(h)} h`}` : `repart le ${shortTime(w.resets_at)} (UTC)`;
}

/** The quota over a period (GET /account/quota/history): a series per window, at most a point per `step` seconds. */
export type AccountQuotaHistory = Schemas["QuotaHistory"];
export type AccountQuotaPeriod = AccountQuotaHistory["period"];

export const QUOTA_PERIODS: readonly { id: AccountQuotaPeriod; label: string }[] = [
  { id: "24h", label: "24 h" },
  { id: "7d", label: "7 j" },
  { id: "30d", label: "30 j" },
];

/** The history as the chart draws it: a series per window, in % used, in pieces as (t in ms, %): a piece stops where the window started
 * again, never drawn through it. */
export function quotaSeries(h: AccountQuotaHistory): { key: string; label: string; pieces: { t: number; v: number }[][] }[] {
  return h.series.map((s) => {
    const pieces: { t: number; v: number }[][] = [];
    for (const p of s.points) {
      if (p.restarted || !pieces.length) pieces.push([]);
      pieces.at(-1)!.push({ t: Date.parse(p.at), v: Math.round(p.used * 1000) / 10 });
    }
    return { key: s.kind, label: WINDOW_LABELS[s.kind] ?? s.kind, pieces };
  });
}

/** What the history says of itself: its step, since when it holds readings, or that it holds none yet. */
export function quotaHistoryStatus(h: AccountQuotaHistory): string {
  if (!h.series.length || !h.since) return "Pas encore de relevé : chaque session qui tourne lit le quota, et la sonde quand on le regarde.";
  const step = h.step < 3600 ? `toutes les ${h.step / 60} min` : "toutes les heures";
  return `Au plus un point ${step}, depuis le ${dayTime(h.since)} (UTC).`;
}
