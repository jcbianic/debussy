import type { Tone } from "~/utils/tone";
import { ago, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Account, AccountCheck, AccountKey } from "./account";

/** the one place a harness is named here; the rest differs by what the account says (`isKeyAccount`) */
const IDENTITY: Record<string, { name: MessageKey; mark: "claude" | "mistral"; read: string }> = {
  claude: { name: tk("account.claudeCode"), mark: "claude", read: "account" },
  vibe: { name: tk("account.key.title"), mark: "mistral", read: "account-vibe" },
};
export const providerIdentity = (harness: string) => IDENTITY[harness] ?? { name: tk("account.claudeCode"), mark: "claude" as const, read: `account-${harness}` };

export const isKeyAccount = (a: Account | AccountKey | null | undefined): a is AccountKey => !!a && "hint" in a;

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
/** Mistral bills an API key by use: no allowance to read */
export const isApiKey = (a: Account | AccountKey | null | undefined): boolean => isKeyAccount(a) && a.plan === "api";
const KEY_API: ProviderWords = { ...KEY, connect: tk("account.key.api.connect"), hint: tk("account.key.api.hint"), openSaid: tk("account.key.api.openSaid"), checkSaid: tk("account.key.api.checkSaid") };
export const providerWords = (a: Account | AccountKey | null | undefined, api = false): ProviderWords => (isKeyAccount(a) ? (api ? KEY_API : KEY) : CODE);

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

export function providerFound(a: Account | AccountKey | null | undefined, { t }: Tongue): string {
  if (!a?.logged_in) return t("account.found.nothing");
  if (isKeyAccount(a)) return t("account.found.key", { hint: a.hint, source: a.source, plan: a.plan ? ` · ${a.plan}` : "" });
  return t("account.found.claude", { who: a.email || a.organization });
}

export const providerChecked = (c: AccountCheck, now: number, tongue: Tongue) =>
  c.ok ? tongue.t("account.verified", { ago: ago(c.at, now, tongue) }) : tongue.t("account.failed.check", { why: c.why });
