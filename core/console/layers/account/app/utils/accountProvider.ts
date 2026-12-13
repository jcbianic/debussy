// What a provider's section says of itself (card 463, T2a), pure: from what is known of the provider, its phase; from the phase, its pill and
// its three steps (1 open the page, 2 paste the code, 3 the automatic check). No Vue, nothing about which provider: the section hands in facts.
import type { Tone } from "~/utils/tone";
import { ago, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Account, AccountCheck, AccountKey } from "./account";

/** Who a harness is on the page: its name, its mark, and the key its account is read under (Claude Code's is the one the header reads too).
 * The one place a harness is named here; what else differs between providers is read off the account (`isKeyAccount`). */
const IDENTITY: Record<string, { name: MessageKey; mark: "claude" | "mistral"; read: string }> = {
  claude: { name: tk("account.claudeCode"), mark: "claude", read: "account" },
  vibe: { name: tk("account.key.title"), mark: "mistral", read: "account-vibe" },
};
export const providerIdentity = (harness: string) => IDENTITY[harness] ?? { name: tk("account.claudeCode"), mark: "claude" as const, read: `account-${harness}` };

/** An account whose login is a key (Mistral Vibe's) and not a code: it says the end of its key (`hint`, "" when too short), which the other does not. */
export const isKeyAccount = (a: Account | AccountKey | null | undefined): a is AccountKey => !!a && "hint" in a;

/** The words of a connection that differ by what is pasted: a code the sign-in page gives, or a key made at a console. */
export interface ProviderWords {
  connect: MessageKey; hint: MessageKey; open: MessageKey; openSaid: MessageKey; link: MessageKey; paste: MessageKey; pasteSaid: MessageKey;
  field: MessageKey; checkSaid: MessageKey; refused: MessageKey; command: MessageKey;
}
const CODE: ProviderWords = {
  connect: tk("account.connect"), hint: tk("account.connectHint"), open: tk("account.step.open"), openSaid: tk("account.step.openSaid"), link: tk("account.openPageLink"),
  paste: tk("account.step.paste"), pasteSaid: tk("account.step.pasteSaid"), field: tk("account.code"), checkSaid: tk("account.step.checkSaid"),
  refused: tk("account.failed.code"), command: tk("account.command"),
};
const KEY: ProviderWords = {
  connect: tk("account.key.connect"), hint: tk("account.key.hint"), open: tk("account.key.step.open"), openSaid: tk("account.key.step.openSaid"), link: tk("account.key.openConsoleLink"),
  paste: tk("account.key.step.paste"), pasteSaid: tk("account.key.step.pasteSaid"), field: tk("account.key.field"), checkSaid: tk("account.key.step.checkSaid"),
  refused: tk("account.failed.key"), command: tk("account.key.commandLine"),
};
/** A key made for the API instead of a plan's: Mistral bills it by use, so there is no allowance to read (`plan` is the type Vibe read). */
export const isApiKey = (a: Account | AccountKey | null | undefined): boolean => isKeyAccount(a) && a.plan === "api";
/** The words of a Mistral key when « Utiliser une clé API » is chosen: only the words change, not the steps. */
const KEY_API: ProviderWords = { ...KEY, connect: tk("account.key.api.connect"), hint: tk("account.key.api.hint"), openSaid: tk("account.key.api.openSaid"), checkSaid: tk("account.key.api.checkSaid") };
export const providerWords = (a: Account | AccountKey | null | undefined, api = false): ProviderWords => (isKeyAccount(a) ? (api ? KEY_API : KEY) : CODE);

/** What the section knows. `verifying`: the check that follows a connection made in this page (the forced probe): not started, under way, or failed. */
export interface ProviderKnown {
  loggedIn: boolean; login: boolean; starting: boolean; urlFailed: boolean; sending: boolean; codeFailed: boolean;
  verifying: "idle" | "running" | "failed"; differs: boolean;
}
export type ProviderPhase = "out" | "step1" | "failUrl" | "sending" | "failCode" | "checking" | "failCheck" | "in" | "differs";
export type StepState = "wait" | "current" | "busy" | "done" | "failed";

export function providerPhase(k: ProviderKnown): ProviderPhase {
  if (k.loggedIn) return k.verifying === "running" ? "checking" : k.verifying === "failed" ? "failCheck" : k.differs ? "differs" : "in";
  if (k.sending) return "sending";
  if (k.codeFailed) return "failCode";
  if (k.login) return "step1";
  return k.urlFailed ? "failUrl" : "out";
}

/** The pill of the header: « Non connecté » is `outTone` (bad: the sessions stop). */
export function providerPill(phase: ProviderPhase, { t }: Tongue, outTone: Tone = "bad"): { tone: Tone; text: string } {
  switch (phase) {
    case "step1": case "sending": return { tone: "active", text: t("account.state.connecting") };
    case "checking": return { tone: "active", text: t("account.state.checking") };
    case "failCheck": return { tone: "warn", text: t("account.state.unchecked") };
    case "differs": return { tone: "warn", text: t("account.state.other") };
    case "in": return { tone: "ok", text: t("account.state.in") };
    default: return { tone: outTone, text: t("account.state.out") };
  }
}

/** The three steps, each to come (`wait`), under way (`current`, `busy`), done or failed. */
export function providerSteps(phase: ProviderPhase, starting = false): [StepState, StepState, StepState] {
  switch (phase) {
    case "out": return [starting ? "busy" : "wait", "wait", "wait"];
    case "step1": return ["current", "wait", "wait"];
    case "failUrl": return ["failed", "wait", "wait"];
    case "sending": return ["done", "busy", "wait"];
    case "failCode": return ["done", "failed", "wait"];
    case "checking": return ["done", "done", "busy"];
    case "failCheck": return ["done", "done", "failed"];
    default: return ["done", "done", "done"];
  }
}

/** What this machine has, in a line: who Claude Code is logged in to, or the end of a Mistral key with where it is read and its type; or nothing. */
export function providerFound(a: Account | AccountKey | null | undefined, { t }: Tongue): string {
  if (!a?.logged_in) return t("account.found.nothing");
  if (isKeyAccount(a)) return t("account.found.key", { hint: a.hint, source: a.source, plan: a.plan ? ` · ${a.plan}` : "" });
  return t("account.found.claude", { who: a.email || a.organization });
}

/** What the « Vérifier » of the foot found, in words: the account is verified (and when), or why it is not. */
export const providerChecked = (c: AccountCheck, now: number, tongue: Tongue) =>
  c.ok ? tongue.t("account.verified", { ago: ago(c.at, now, tongue) }) : tongue.t("account.failed.check", { why: c.why });
