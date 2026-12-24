import type { Schemas } from "~/utils/gateway.gen";
import type { CatalogueEntry, Destination, PageCommands } from "~/utils/keys";
import type { Brand, NavItem } from "~/utils/nav";
import { changeSaid } from "../../../../app/utils/attention.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import { errorCode } from "../../../../app/utils/gateway.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Persona } from "~/utils/persona";
import type { Tone } from "~/utils/tone";

export type Instance = Schemas["Instance"];
export type About = Schemas["About"];
export type UpdateCheck = Schemas["UpdateCheck"];
export type Upkeep = Omit<Schemas["UpkeepState"], "phase"> & { phase: Phase };
export type Updating = Schemas["Updating"];
export type Waiting = Schemas["debussy__instance__service__Waiting"];

export type InstanceRepository = Schemas["InstanceRepository"];
export type InstanceAligned = Schemas["Aligned"];
export type Attention = Schemas["Attention"];
export type AttentionAct = NonNullable<Attention["act"]>;
export type Change = Schemas["Change"];
export type Phase = Required<Schemas["Phase"]>;
/** Where the instance stands in its setup (GET /instance/setup): seven steps, the next one, whether the region shows (ADR 0117). */
export type InstanceSetup = Schemas["Setup"];
export type InstanceSetupStep = Schemas["SetupStep"];
export type InstanceSession = Schemas["SessionView"];
export type InstanceSteward = Schemas["AssignmentDetail"];
export type InstanceTold = Schemas["Told"];
export type InstanceShortcuts = Schemas["Shortcuts"];
export type InstanceArtifactsFirst = Schemas["ArtifactsFirst"];
export type InstanceConsoleCommand = Schemas["ConsoleCommand"];

/** An extension the instance declares, and how it loaded at start (ADR 0057): `loaded`, `off`, `absent` or `failed`, and why. */
export type InstanceExtension = Schemas["Extension"];

export type InstanceLogins = Schemas["Logins"];
export type InstanceInvited = Schemas["Invited"];
export type DirectorPersona = Schemas["Persona"];

export interface Fact { label: string; value: string; mono?: boolean; changed?: boolean }

export function updateLag(c: UpdateCheck, { t }: Tongue): string {
  return t("instance.update.lagVersion", { n: c.behind.length });
}

export function updateVerdict(c: UpdateCheck, tongue: Tongue): { tone: Tone; text: string } {
  const { t } = tongue;
  if (c.latest === null) return { tone: "neutral", text: t("instance.update.nothing") };
  const on = c.channel === "nightly" ? t("instance.update.nightlies") : "";
  if (c.up_to_date) return { tone: "ok", text: t("instance.update.current", { on, latest: c.latest }) };
  return { tone: "warn", text: t("instance.update.behind", { lag: updateLag(c, tongue), on, list: c.behind.join(", ") }) };
}

/** The version of Debussy that runs: its package's, and from a checkout the commit (`0.1.0+4853a38`), which a dev instance moves by.
 * Given the last check by tag, the version it counts from is the one said, so that a page never shows two (`About` is read once, the
 * check is read again: after an update, the second is the newer). */
export function debussyVersion(a: About, u?: UpdateCheck | null): string {
  if (a.commit) return `${a.debussy}+${a.commit}`;
  return u ? u.running : a.debussy;
}

export const ledgerMismatch = (u: Pick<Upkeep, "attention"> | null | undefined): Attention | null =>
  u?.attention.find((a) => a.kind === "ledger_mismatch") ?? null;

export const instanceAlert = (u: Pick<Upkeep, "attention"> | null | undefined): Attention | null =>
  u?.attention.find((a) => a.kind === "no_taker") ?? ledgerMismatch(u);

export const instancePillTone = (verdict: Tone | null | undefined, mismatch: Attention | null): Tone => (mismatch ? "bad" : (verdict ?? "neutral"));

export function updatePill(c: UpdateCheck | null | undefined, tongue: Tongue): string | null {
  const { t } = tongue;
  if (!c?.behind.length) return null;
  return t("instance.update.pillTag", { latest: c.latest });
}

export interface TrackStop { label: string; at: "running" | "behind" | "skipped" }

export function instanceVersionTrack(c: UpdateCheck): TrackStop[] {
  const b = c.behind;
  const above: TrackStop[] = b.length <= 3
    ? b.map((label) => ({ label, at: "behind" }))
    : [{ label: b[0]!, at: "behind" }, { label: `+${b.length - 2}`, at: "skipped" }, { label: b.at(-1)!, at: "behind" }];
  return [{ label: c.running, at: "running" }, ...above];
}

/** What the instance's link says under its name: Debussy's lag when behind, else Debussy's version. */
export function instanceHint(a: About | null | undefined, u: UpdateCheck | null | undefined, tongue: Tongue): string {
  const { t } = tongue;
  if (u?.behind.length) return t("instance.update.hintLag", { lag: updateLag(u, tongue) });
  return a ? t("instance.update.hintVersion", { version: debussyVersion(a, u) }) : ENGINE_NAME;
}

export const displayName = (a: About | null | undefined): string => a?.instance?.name ?? "Debussy";

export const instanceInitial = (a: About | null | undefined): string => displayName(a).trim().charAt(0).toUpperCase() || "D";

const iconQuery = (i: Instance, stamp: number): string => `v=${encodeURIComponent(`${i.icon}@${i.version}`)}${stamp ? `&t=${stamp}` : ""}`;

export function instanceIconUrl(i: Instance | null | undefined, stamp = 0): string | null {
  return i?.icon ? `/api/instance/icon?${iconQuery(i, stamp)}` : null;
}

/** The console's favicon: drawn by the gateway from the instance's icon, else Debussy's own. */
export function instanceFaviconUrl(i: Instance | null | undefined, stamp = 0): string {
  return i?.icon ? `/api/instance/favicon?${iconQuery(i, stamp)}` : "/debussy.svg";
}

export function instanceBrand(a: About | null | undefined, stamp = 0): Brand {
  return a?.instance ? { name: a.instance.name, logo: instanceIconUrl(a.instance, stamp), by: "Debussy" } : { name: "Debussy", logo: null, by: "console" };
}

export function instanceTitle(page: string | null | undefined, a: About | null | undefined, hand?: number | null): string {
  const name = displayName(a);
  const title = page && page !== name ? `${page} · ${name}` : name;
  return hand ? `(${hand}) ${title}` : title;
}

export const instanceProductUrl = (product: string): string => `https://github.com/${product}`;

export function instanceEngine(a: About, { t }: Tongue): string {
  if (a.checkout) return t("instance.update.engineCheckout");
  return a.pinned ? t("instance.update.enginePinned", { pinned: a.pinned }) : t("instance.update.engineInstalled");
}

/** The definition's facts (the file as it is now, else what runs), the changed fields marked. */
export function instanceDefinitionFacts(i: Instance, changes: readonly Change[] = [], { t }: Tongue): Fact[] {
  const changed = new Set(changes.map((c) => c.field));
  return [
    { label: t("instance.definition.name"), value: i.name, changed: changed.has("name") },
    { label: t("instance.definition.id"), value: i.id, mono: true, changed: changed.has("id") },
    { label: t("instance.definition.version"), value: i.version, mono: true, changed: changed.has("version") },
    { label: t("instance.definition.product"), value: i.product ?? "", mono: true, changed: changed.has("product") },
    { label: t("instance.definition.iconFact"), value: i.icon ?? "", mono: true, changed: changed.has("icon") },
    { label: t("instance.definition.portsFact"), value: t("instance.definition.ports", { gateway: i.ports.gateway, console: i.ports.console }), mono: true, changed: changed.has("ports") },
  ];
}

const STAGE_WORDS: Record<string, MessageKey> = {
  preparing: tk("instance.last.stage.preparing"), ready: tk("instance.last.stage.ready"), switching: tk("instance.last.stage.switching"),
};

export function instanceLastRestart(p: Phase | null | undefined, ago: (iso: string) => string, { t, label }: Tongue): { tone: Tone; text: string } | null {
  if (!p || p.state === "nothing" || !p.kind) return null;
  const update = p.kind === "update";
  if (p.state === "asked" || p.state === "going" || !p.done_at) {
    const to = update && p.target ? ` ${t("instance.last.to", { target: p.target })}` : "";
    const stage = p.stage ? ` (${label(STAGE_WORDS[p.stage]!)})` : "";
    return { tone: "active", text: update ? t("instance.last.goingUpdate", { to, stage, ago: ago(p.asked_at) }) : t("instance.last.goingRestart", { stage, ago: ago(p.asked_at) }) };
  }
  if (p.state === "failed") {
    const text = update ? t("instance.last.failedUpdate", { ago: ago(p.done_at) }) : t("instance.last.failedRestart", { ago: ago(p.done_at) });
    return { tone: "bad", text: p.why ? t("instance.last.why", { text, why: p.why }) : text };
  }
  if (!update) return { tone: "ok", text: t("instance.last.restarted", { ago: ago(p.done_at) }) };
  const done = t("instance.last.updated", { ago: ago(p.done_at), version: p.debussy });
  return p.pin ? { tone: "warn", text: t("instance.last.pinNotPushed", { done, pin: p.pin }) } : { tone: "ok", text: done };
}

export const instanceVersions = (a: About | null | undefined, u: UpdateCheck | null | undefined): string[] =>
  a?.updatable && !a.checkout && u ? [...u.behind] : [];

export const instanceBusy = (u: Upkeep | null | undefined, kind: Transition["kind"]): boolean => {
  if (!u) return false;
  if (kind === "update") return !!u.update && u.update.step !== "done" && !u.update.reason && !u.update.held;
  return (u.phase.state === "asked" || u.phase.state === "going") && u.phase.kind === kind;
};

export function instanceActButton(act: AttentionAct, { t }: Tongue): { label: string; icon: string; confirm?: string } | null {
  switch (act) {
    case "restart": return { label: t("instance.acts.restart"), icon: "i-lucide-rotate-cw", confirm: t("instance.acts.restartConfirm") };
    case "update": return { label: t("instance.acts.update"), icon: "i-lucide-download", confirm: t("instance.acts.updateConfirm") };
    case "start": return { label: t("instance.acts.start"), icon: "i-lucide-message-square-plus" };
    case "open": return { label: t("instance.acts.open"), icon: "i-lucide-arrow-right" };
    case "library": return { label: t("instance.acts.library"), icon: "i-lucide-arrow-right" };
    case "connectors": return { label: t("instance.acts.connectors"), icon: "i-lucide-arrow-right" };
    case "agents": return { label: t("instance.acts.agents"), icon: "i-lucide-arrow-right" };
    default: return null;
  }
}

export const attentionAgents = (a: Attention): readonly { id: string; name: string; title: string; description: string }[] => {
  const seen = new Map<string, { id: string; name: string; title: string; description: string }>();
  for (const x of [...a.connectors.flatMap((c) => c.agents), ...a.agents]) if (!seen.has(x.id)) seen.set(x.id, x);
  return [...seen.values()];
};

/** What an attention offers to copy: the command the gateway gave for a connector (`command`: only a remote server that needs its login has one), the command that pulls the instance's repository (`repo_behind`: the module Git's, as it came) and the one that starts `debussy start` again (`no_taker`); `server` is then empty. */
export const attentionCommands = (a: Attention): readonly { id: string; server: string; command: string }[] =>
  a.kind === "repo_behind" ? (a.command ? [{ id: "repository", server: "", command: a.command }] : [])
    : a.kind === "no_taker" ? (a.command ? [{ id: "start", server: "", command: a.command }] : [])
    : a.connectors.filter((c) => c.command).map((c) => ({ id: c.server, server: c.server, command: c.command }));

export const connectorsPath = (a: Attention | undefined): string =>
  `/library/connectors${a?.connectors[0] ? `#mcp-${a.connectors[0].server}` : ""}`;

export type RefusedAct = "update" | "restart" | "publish";
const REFUSED: Record<RefusedAct, { said: MessageKey; kept: MessageKey }> = {
  update: { said: tk("instance.refused.update"), kept: tk("instance.refused.nothingWritten") },
  restart: { said: tk("instance.refused.restart"), kept: tk("instance.refused.nothingWritten") },
  publish: { said: tk("instance.refused.publish"), kept: tk("instance.refused.draftKept") },
};

export function instanceRefusal(e: unknown, act: RefusedAct, { t, label }: Tongue): string | null {
  if (errorCode(e) !== "NO_TAKER") return null;
  return `${label(REFUSED[act].said)} ${t("instance.refused.then")} ${label(REFUSED[act].kept)}`;
}

/** A restart or an update seen from the page: asked, going (taken: the gateway still answers), down (it no longer does: only the console
 * sees that), back (the phase is done or failed). */
export interface Transition { kind: "restart" | "update"; phase: "asked" | "going" | "down" | "back" }

const STEP_AT: Record<Updating["step"], number> = { asked: 0, publishing: 0, aligning: 1, preparing: 2, ready: 3, switching: 4, done: 5 };
const REASON_AT: Partial<Record<Updating["reason"], number>> = { conflict: 0, failed: 0, align_refused: 1 };

export function instanceTransitionSteps(tr: Transition, update: Updating | null | undefined, { t }: Tongue): { label: string; state: "done" | "now" | "held" | "todo" | "bad" }[] {
  if (tr.kind === "restart") {
    const at = { asked: 0, going: 1, down: 1, back: 3 }[tr.phase];
    return [t("instance.transition.asked"), t("instance.transition.going"), t("instance.transition.back")].map((label, i) => ({ label, state: i < at ? "done" : i === at ? "now" : "todo" }));
  }
  const labels = [
    t("instance.transition.publish"), t("instance.transition.align"),
    update && !update.target ? t("instance.transition.prepCheckout") : t("instance.transition.prepInstalled"),
    t("instance.transition.ready"), t("instance.transition.switch"), t("instance.transition.done"),
  ];
  const first = update && !update.target ? 2 : 0;
  const step = update ? STEP_AT[update.step] : 0;
  const bad = update?.reason ? (REASON_AT[update.reason] ?? step) : -1;
  const at = (tr.phase === "back" || update?.step === "done") && !update?.reason ? labels.length : tr.phase === "down" ? Math.max(step, 4) : step;
  return labels.map((label, i): { label: string; state: "done" | "now" | "held" | "todo" | "bad" } => ({ label, state: i === bad ? "bad" : bad >= 0 ? (i < bad ? "done" : "todo") : i < at ? "done" : i === at ? (update?.held ? "held" : "now") : "todo" })).slice(first);
}

export function instanceTransitionTitle(tr: Transition, update: Updating | null | undefined, { t }: Tongue): string {
  if (tr.kind === "restart") return tr.phase === "back" ? t("instance.transition.restartBack") : t("instance.transition.restarting");
  const target = update?.target ?? "";
  if (update?.reason) return t("instance.transition.failedTo", { target, running: update.running });
  if (tr.phase === "back") return t("instance.transition.updateBack");
  if (update?.held) return t("instance.transition.held", { target });
  return target ? t("instance.transition.updatingTo", { target }) : t("instance.transition.updating");
}

/** The transition followed after a read of the upkeep: `prev` the former one, `u` what the gateway says (null: it does not answer). A restart goes by its phase; an update by its own field `update`, which says `asked` at the click whatever the former cycle was.
 * No answer in between: down. An answer no longer under way (done, failed or gone): back. What was over before the page followed it is not followed. */
export function nextInstanceTransition(prev: Transition | null, u: Upkeep | null): Transition | null {
  if (u === null) return prev && prev.phase !== "back" ? { ...prev, phase: "down" } : prev;
  const p = u.phase, up = u.update;
  if ((p.state === "asked" || p.state === "going") && p.kind === "restart") return { kind: "restart", phase: prev?.phase === "down" && p.state === "going" ? "down" : p.state };
  if (up && up.step !== "done" && !up.reason) {
    return { kind: "update", phase: prev?.kind === "update" && prev.phase === "down" && up.step !== "asked" ? "down" : up.step === "asked" ? "asked" : "going" };
  }
  return prev && prev.phase !== "back" ? { ...prev, phase: "back" } : prev;
}

/** The Instance Steward's entry, the last of the Opération section: the instance's sessions, where one talks to it. It is never the current page: `match` carries
 * a fragment, which no path has, so that the Instance at the sidebar's foot stays the one that is. Its command is named, the address being no id (`go.instance.steward`). */
export const INSTANCE_STEWARD_NAV: NavItem = { id: "instance-steward", to: "/instance#instance-sessions", match: "/instance#instance-sessions", label: tk("instance.steward"), icon: "i-lucide-bot-message-square", command: "go.instance.steward", keys: ["g m"] };

/** The Raccourcis page: the console's commands, their keys, and the instance's choice, edited (ADR 0031). */
export const SHORTCUTS_PAGE = { to: "/instance/shortcuts", label: tk("instance.shortcutsTitle"), icon: "i-lucide-keyboard" } as const satisfies Destination;

export const SHORTCUTS_COMMANDS: PageCommands = { page: tk("instance.shortcuts"), list: [
  { id: "shortcuts.save", label: tk("instance.commands.save"), icon: "i-lucide-save", keys: ["meta+s"] },
] };

export const INSTANCE_FILE = "debussy.toml";
export const ENGINE_NAME = "Debussy";
export const BOARD_FILE = "boards/<id>.toml";
export const SHORTCUTS_TABLE = "debussy.toml · [shortcuts]";
export const SHORTCUT_EXAMPLES = { one: "? · / · u · escape · f5", chord: "meta+k · ctrl+alt+b · shift+a", two: "g s", several: "meta+k, ?", meta: "meta", alt: "alt" } as const;

export const SHORTCUT_NONE = "aucun";

export const instanceShortcutDraft = (chosen: Readonly<Record<string, readonly string[]>>): Record<string, string> =>
  Object.fromEntries(Object.entries(chosen).map(([id, keys]) => [id, keys.join(", ") || SHORTCUT_NONE]));

export const instanceShortcutChoice = (draft: Readonly<Record<string, string>>): Record<string, string[]> =>
  Object.fromEntries(Object.entries(draft).flatMap(([id, text]) => {
    const t = text.trim();
    if (!t) return [];
    return [[id, t.toLowerCase() === SHORTCUT_NONE ? [] : t.split(/\s*,\s*/).filter(Boolean)]];
  }));

/** Whether the fields say something else than the instance chooses now. */
export const instanceShortcutsChanged = (draft: Readonly<Record<string, string>>, chosen: Readonly<Record<string, readonly string[]>>): boolean => {
  const said = (d: Readonly<Record<string, string>>) => JSON.stringify(Object.entries(d).map(([id, t]) => [id, t.trim()]).filter(([, t]) => t).sort());
  return said(draft) !== said(instanceShortcutDraft(chosen));
};

/** The fields once the keys are read again: what was typed stays, the others say what is chosen now (a save writes them all). */
export const instanceShortcutKept = (draft: Readonly<Record<string, string>>, was: Readonly<Record<string, readonly string[]>>, now: Readonly<Record<string, readonly string[]>>): Record<string, string> => {
  const before = instanceShortcutDraft(was);
  return { ...instanceShortcutDraft(now), ...Object.fromEntries(Object.entries(draft).filter(([id, text]) => text.trim() !== (before[id] ?? ""))) };
};

export const instanceShortcutCommands = (catalogue: readonly CatalogueEntry[]): InstanceConsoleCommand[] =>
  catalogue.map((e) => ({ id: e.id, label: e.label, page: e.page, keys: [...e.own] }));

export function instanceShortcutsSaid(s: InstanceShortcuts | null | undefined, { t }: Tongue): string {
  if (!s) return "";
  if (s.problem) return t("instance.shortcut.problem", { problem: s.problem });
  const n = Object.keys(s.chosen).length;
  return n ? t("instance.shortcut.chosen", { n }) : t("instance.shortcut.chosenNone");
}

export function stewardWork(sessions: readonly InstanceSession[]): { running: number; pending: number } {
  return {
    running: sessions.filter((s) => s.status === "running" || s.status === "starting").length,
    pending: sessions.reduce((n, s) => n + s.pending, 0),
  };
}

type StewardAgent = Pick<Persona, "id" | "name" | "title">;
/** Its name, when it has one: with no persona it is named by its id, or by its role, and the role alone is said. */
const stewardOwn = (a: StewardAgent | null, role: string) => (a && a.name !== role && a.name !== a.id ? a.name : "");
const stewardRole = (a: StewardAgent | null, { t }: Tongue) => a?.title || t("instance.steward");

/** The instance's steward as the header, the sidebar and its section name it, born or not: its persona, then its role (« Satie · Instance Steward »), as /agents does. */
export function stewardNamed(a: StewardAgent | null, tongue: Tongue): string {
  const role = stewardRole(a, tongue);
  return [stewardOwn(a, role), role].filter(Boolean).join(" · ");
}

/** What the pill says whole, to a pointer and to a screen reader: the agent, never the instance, then where it stands. */
export function stewardSaid(a: StewardAgent | null, sessions: readonly InstanceSession[], tongue: Tongue): string {
  const role = stewardRole(a, tongue);
  const own = stewardOwn(a, role);
  const { t } = tongue;
  return t("instance.stewardPill.said", { who: own ? `${own} (${role})` : role, text: stewardText(sessions, tongue) });
}

/** Where the steward stands: no conversation yet, what is at work, or that it rests. */
export function stewardText(sessions: readonly InstanceSession[], { t }: Tongue): string {
  if (!sessions.length) return t("instance.stewardPill.unborn");
  const { running, pending } = stewardWork(sessions);
  const parts = [running ? t("instance.stewardPill.running", { n: running }) : "", pending ? t("instance.stewardPill.pending", { n: pending }) : ""].filter(Boolean);
  return parts.length ? parts.join(" · ") : t("instance.stewardPill.rest");
}

export const EXTENSIONS_NAV: NavItem = { id: "extensions", to: "/extensions", match: "/extensions", label: tk("instance.extensions"), icon: "i-lucide-puzzle", keys: ["g x"] };

/** The Extensions link with a warning badge when extensions are `failed` (a layer that broke the build, an extension that did not start): their count, said aloud. Nothing at none. */
export function extensionsAlert(nav: NavItem, extensions: readonly Pick<InstanceExtension, "state">[], { t }: Tongue): NavItem {
  const n = extensions.filter((e) => e.state === "failed").length;
  return n ? { ...nav, badge: n, badgeTone: "warn", badgeLabel: t("instance.extension.faultCount", { n }) } : nav;
}

const EXTENSION_STATES: Record<InstanceExtension["state"], { label: MessageKey; tone: Tone }> = {
  loaded: { label: tk("instance.extension.loaded"), tone: "ok" },
  off: { label: tk("instance.extension.off"), tone: "neutral" },
  absent: { label: tk("instance.extension.absent"), tone: "warn" },
  failed: { label: tk("instance.extension.failed"), tone: "bad" },
};

export const extensionState = (e: Pick<InstanceExtension, "state">, { label }: Tongue): { label: string; tone: Tone } => {
  const s = EXTENSION_STATES[e.state];
  return { label: label(s.label), tone: s.tone };
};

export function extensionWhy(e: InstanceExtension, { t }: Tongue): string {
  if (e.why) return e.why;
  return e.state === "off" ? t("instance.extension.offWhy") : "";
}

export function extensionSuggestions(e: InstanceExtension | null, { t }: Tongue): string[] {
  if (!e) return [t("instance.extension.suggestGeneral1"), t("instance.extension.suggestGeneral2")];
  if (e.state === "loaded") return [t("instance.extension.suggestLoaded1"), t("instance.extension.suggestLoaded2")];
  if (e.state === "off") return [t("instance.extension.suggestOff1"), t("instance.extension.suggestOff2")];
  return [t("instance.extension.suggestOther1"), t("instance.extension.suggestOther2")];
}

export function instanceExtensionsSaid(es: readonly InstanceExtension[] | undefined, { t }: Tongue): string {
  if (!es) return "…";
  if (!es.length) return t("instance.extension.none_said");
  const loaded = es.filter((e) => e.state === "loaded").length;
  return `${t("instance.extension.declared", { n: es.length })} · ${t("instance.extension.loadedCount", { n: loaded })}`;
}

export function instanceExtensionsRestart(u: Pick<Upkeep, "changed" | "changes"> | null | undefined, tongue: Tongue): string {
  const { t } = tongue;
  if (!u?.changed) return "";
  return u.changes.map((c) => changeSaid(c, tongue)).join(" · ") || t("instance.extension.restartChanges");
}
