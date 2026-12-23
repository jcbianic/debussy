import type { Schemas } from "~/utils/gateway.gen";
import type { Destination } from "~/utils/keys";
import type { Tone } from "~/utils/tone";
import { quotaReopening } from "../../../../app/utils/attention.ts";
import { ago, dayTime, hour, shortTime, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type Account = Schemas["Account"];
export type AccountLogin = Schemas["Login"];
export type AccountKey = Schemas["KeyAccount"];
export type AccountProvider = Schemas["AccountProvider"];
export type AccountCheck = Schemas["AccountCheck"];
export type AccountExpected = Schemas["Expected"];

const PLANS: Record<string, string> = { pro: "Claude Pro", max: "Claude Max", team: "Claude Team", enterprise: "Claude Enterprise" };
const PROVIDERS: Record<string, string> = { firstParty: "Anthropic", bedrock: "Amazon Bedrock", vertex: "Google Vertex AI", foundry: "Microsoft Foundry" };

export interface Fact { label: string; value: string; mono?: boolean }

export const ACCOUNT_PAGE = { to: "/account", label: tk("account.title"), icon: "i-lucide-user-round", keys: ["g c"] } as const satisfies Destination;

function keyVerdict(a: AccountKey, { t }: Tongue): { tone: Tone; text: string } {
  if (!a.logged_in) return { tone: "neutral", text: t("account.key.verdict.out") };
  return { tone: "ok", text: a.hint ? t("account.key.verdict.in", { hint: a.hint }) : t("account.key.verdict.set") };
}

const KEY_TYPES: Record<string, MessageKey> = { chat: tk("account.key.type.chat"), api: tk("account.key.type.api") };

export function keyWho(a: AccountKey, tongue: Tongue): { name: string; line: string[] } {
  const { t, label } = tongue;
  const name = a.plan ? (KEY_TYPES[a.plan] ? label(KEY_TYPES[a.plan]!) : a.plan) : keyVerdict(a, tongue).text;
  return { name, line: [...(a.hint ? [t("account.key.line", { hint: a.hint })] : []), ...(a.plan === "api" ? [t("account.key.billedByUse")] : [])] };
}

const KEY_PLANS: Record<string, MessageKey> = { chat: tk("account.key.plan.chat"), api: tk("account.key.plan.api") };

/** Vibe's cache: `chat` is the subscription, `api` the API; unknown until Vibe has run; nothing of who, which Vibe does not say */
export function keyFacts(a: AccountKey, { t, label }: Tongue): Fact[] {
  const facts: Fact[] = [
    { label: t("account.key.fact.key"), value: a.hint ? `…${a.hint}` : "", mono: true },
    { label: t("account.key.fact.source"), value: a.source, mono: true },
  ];
  const plan = a.plan ? (KEY_PLANS[a.plan] ? label(KEY_PLANS[a.plan]!) : a.plan) : t("account.key.plan.unknown");
  return [...facts.filter((f) => f.value !== ""), { label: t("account.key.fact.plan"), value: plan }];
}

export function accountWho(a: Account, { t }: Tongue): { name: string; line: string[] } {
  return { name: a.email || t("account.state.in"), line: [PLANS[a.plan] ?? a.plan, a.organization].filter((x) => x !== "") };
}

export function accountDetails(a: Account, tongue: Tongue): Fact[] {
  const said = [tongue.t("account.fact.email"), tongue.t("account.fact.organization"), tongue.t("account.fact.plan")];
  return accountFacts(a, tongue).filter((f) => !said.includes(f.label));
}

export function accountExpectedSaid(e: AccountExpected, { t }: Tongue): string {
  if (!e.differs) return "";
  return t("account.expectedSaid", { seen: e.seen, email: e.email });
}

function accountFacts(a: Account, { t }: Tongue): Fact[] {
  const facts: Fact[] = [
    { label: t("account.fact.email"), value: a.email },
    { label: t("account.fact.organization"), value: a.organization },
    { label: t("account.fact.plan"), value: PLANS[a.plan] ?? a.plan },
    { label: t("account.fact.provider"), value: PROVIDERS[a.provider] ?? a.provider },
    { label: t("account.fact.method"), value: a.method, mono: true },
    { label: t("account.fact.expires"), value: a.expires_at, mono: true },
  ];
  return facts.filter((f) => f.value !== "");
}

/** `ok`: the quota answered and the cards restart (ADR 0094) */
export interface AccountTried { at: string; ok: boolean; n: number }

// Optional: Claude Code's fixtures, and a gateway older than the console, do not say these fields.
export type AccountQuotaWindow = Omit<Schemas["QuotaWindow"], "beyond"> & { beyond?: Schemas["QuotaWindow"]["beyond"] };
type AccountReading = Omit<NonNullable<Schemas["Quota"]["reading"]>, "windows" | "blank"> & { windows: AccountQuotaWindow[]; blank?: Schemas["Reading"]["blank"] };
export type AccountQuota = Omit<Schemas["Quota"], "reading"> & { reading: AccountReading | null };

const WINDOW_SHORT: Record<string, MessageKey> = { five_hour: tk("account.windowShort.five_hour"), seven_day: tk("account.windowShort.seven_day"), seven_day_opus: tk("account.windowShort.seven_day_opus"), seven_day_sonnet: tk("account.windowShort.seven_day_sonnet"), month: tk("account.windowShort.month") };
const WINDOW_LABELS: Record<string, MessageKey> = { five_hour: tk("account.window.five_hour"), seven_day: tk("account.window.seven_day"), seven_day_opus: tk("account.window.seven_day_opus"), seven_day_sonnet: tk("account.window.seven_day_sonnet"), month: tk("account.window.month") };
const windowWord = (table: Record<string, MessageKey>, kind: string, { label }: Tongue) => (table[kind] ? label(table[kind]!) : kind);

export const quotaShort = (w: AccountQuotaWindow, tongue: Tongue) => windowWord(WINDOW_SHORT, w.kind, tongue);
export const quotaLabel = (w: AccountQuotaWindow, tongue: Tongue) => windowWord(WINDOW_LABELS, w.kind, tongue);

/** a window that started again since it was read is not known: « — » */
export const quotaPct = (w: AccountQuotaWindow) => (w.reset ? "—" : `${Math.round(w.used * 100)} %`);

export function quotaPace(w: AccountQuotaWindow, { t }: Tongue): string {
  if (w.target == null || w.pace === "unknown") return "";
  const target = Math.round(w.target * 100);
  return w.pace === "on" ? t("account.pace.on", { target }) : w.pace === "above" ? t("account.pace.above", { target }) : t("account.pace.below", { target });
}

export type AccountPacing = Schemas["Pacing"];
export type AccountPaceMode = "burn" | "target";
export type AccountPaceKind = "five_hour" | "seven_day";
export const PACE_KINDS: readonly { id: AccountPaceKind; label: MessageKey }[] = [
  { id: "five_hour", label: tk("account.windowShort.five_hour") },
  { id: "seven_day", label: tk("account.windowShort.seven_day") },
];

export function pacingState(q: AccountQuota, { t }: Tongue): string {
  const p = q.pacing;
  if (!p || p.mode !== "target") return "";
  return p.held || t("account.pacing.within");
}

export function pacingFollowed(q: AccountQuota, tongue: Tongue): string {
  const { t } = tongue;
  const p = q.pacing;
  if (!p) return "";
  const label = windowWord(WINDOW_LABELS, p.kind, tongue);
  const w = q.reading?.windows.find((x) => x.kind === p.kind);
  return w?.target == null || w.reset ? label : t("account.pacing.followed", { window: label, target: Math.round(w.target * 100) });
}

export const accountTone = (level: AccountQuota["level"]): Tone => level;

export function quotaSeen(q: AccountQuota, now: number, tongue: Tongue): string {
  const { t } = tongue;
  const r = q.reading;
  if (!r) return t("account.seen.never");
  const by = r.source === "run" ? t("account.seen.bySession", { name: r.session_name }) : r.source === "provider" ? t("account.seen.byProvider") : t("account.seen.byProbe");
  return t("account.seen.read", { ago: ago(r.seen_at, now, tongue), by, stale: q.fresh ? "" : t("account.seen.stale") });
}

export function quotaResets(w: Pick<AccountQuotaWindow, "resets_at">, now: number, zone: string, tongue: Tongue): string {
  const { t } = tongue;
  const at = Date.parse(w.resets_at);
  if (Number.isNaN(at)) return "—";
  if (at <= now) return t("account.resets.done");
  const h = (at - now) / 3_600_000;
  if (h >= 24) return t("account.resets.on", { when: shortTime(w.resets_at, zone, tongue, now) });
  return h < 1 ? t("account.resets.inMin", { n: Math.max(1, Math.round(h * 60)) }) : t("account.resets.inHour", { n: Math.round(h) });
}

export type AccountQuotaHistory = Schemas["QuotaHistory"];
export type AccountQuotaPeriod = AccountQuotaHistory["period"];

export const QUOTA_PERIODS: readonly { id: AccountQuotaPeriod; label: MessageKey }[] = [
  { id: "24h", label: tk("account.period.day") },
  { id: "7d", label: tk("account.period.week") },
  { id: "30d", label: tk("account.period.month") },
];

/** a piece stops where the window started again, never drawn through it */
export function quotaSeries(h: AccountQuotaHistory, tongue: Tongue): { key: string; label: string; pieces: { t: number; v: number }[][] }[] {
  return h.series.map((s) => {
    const pieces: { t: number; v: number }[][] = [];
    for (const p of s.points) {
      if (p.restarted || !pieces.length) pieces.push([]);
      pieces.at(-1)!.push({ t: Date.parse(p.at), v: Math.round(p.used * 1000) / 10 });
    }
    return { key: s.kind, label: windowWord(WINDOW_LABELS, s.kind, tongue), pieces };
  });
}

export function quotaHistoryStatus(h: AccountQuotaHistory, zone: string, tongue: Tongue): string {
  const { t } = tongue;
  if (!h.series.length || !h.since) return t("account.noHistory");
  const step = h.step < 3600 ? t("account.everyMin", { n: h.step / 60 }) : t("account.everyHour");
  return t("account.historyStatus", { step, since: dayTime(h.since, zone, tongue) });
}

export function quotaHold(q: AccountQuota, queued: number, now: number, zone: string, tongue: Tongue): { title: string; detail: string; at: string } {
  const { t } = tongue;
  const window = q.closed?.kind === "five_hour" ? t("shell.attention.quota.fiveHour") : t("shell.attention.quota.sevenDay");
  const again = q.closed ? quotaReopening(q.closed.until, now, zone, tongue) : null;
  const line = again ? t("account.hold.reopens", { at: again.at, in: again.in }) : t("account.hold.unknown");
  return {
    title: t("account.hold.title", { window }),
    detail: queued > 0 ? `${t("account.hold.queued", { n: queued })} ${line}` : line,
    at: again?.at ?? "",
  };
}

export function quotaResumed(queued: number, { t }: Tongue): { title: string; detail: string } {
  return { title: t("account.hold.resumed"), detail: queued > 0 ? t("account.hold.resumedCards", { n: queued }) : "" };
}

export const quotaTriedAt = (at: string, zone: string): string => hour(at, zone);

/** "billed": an API key, no allowance, paid by use; "denied": the key may not see its usage (Mistral says it by a 403) */
export function allowanceOf(q: AccountQuota | null): "unread" | "empty" | "windows" | "billed" | "denied" {
  const r = q?.reading;
  if (!r) return "unread";
  if (r.blank) return r.blank;
  return r.windows.length ? "windows" : "empty";
}

export const quotaBeyond = (w: AccountQuotaWindow, { t }: Tongue): string => (w.beyond === "billed" ? t("account.allowance.beyond") : "");

export function quotaClosed(q: AccountQuota, now: number, zone: string, tongue: Tongue): string {
  if (q.closed?.kind !== "month") return "";
  const { t } = tongue;
  return t("account.allowance.closed", { resets: quotaResets({ resets_at: q.closed.until }, now, zone, tongue) });
}

export function quotaWorst(...levels: (AccountQuota["level"] | null | undefined)[]): Tone {
  const order = ["neutral", "ok", "warn", "bad"] as const;
  return levels.reduce<Tone>((worst, l) => (l && order.indexOf(l as (typeof order)[number]) > order.indexOf(worst as (typeof order)[number]) ? (l as Tone) : worst), "neutral");
}
