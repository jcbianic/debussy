// The instance's pure model in the console: the shapes the gateway returns (GET /instance, /instance/update, /instance/upkeep),
// generated from its contract, and what the Instance page says of them. What waits for the Director (`attention`)
// and what a restart would change (`changes`) are computed by the domain; here, only words and shapes. Without Vue or Nuxt.
import type { Schemas } from "~/utils/gateway.gen";
import type { CatalogueEntry, Destination, PageCommands } from "~/utils/keys";
import type { Brand, NavItem } from "~/utils/nav";
import { changeSaid } from "../../../../app/utils/attention.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import { errorCode } from "../../../../app/utils/gateway.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tone } from "~/utils/tone";

/** An instance's definition (its `debussy.toml`), the same for everyone who runs it. */
export type Instance = Schemas["Instance"];
/** What runs: Debussy's version, the checkout it runs from (null: installed), the instance (null: bare), its state, its mode on this
 * machine (`dev`: the checkout of Debussy a dev instance runs from, null in production; kept in the ledger, not in the definition),
 * and whether the console may update it (`updatable`). */
export type About = Schemas["About"];
/** Debussy's versions above the running one: the tags its channel publishes. */
export type UpdateCheck = Schemas["UpdateCheck"];
/** The instance's upkeep (GET /instance/upkeep): its sessions, its definition and what changed in it, the phase of the restart and
 * update cycle, the pause, the Product, and what waits for the Director. */
export type Upkeep = Omit<Schemas["UpkeepState"], "phase"> & { phase: Phase };
/** Where the update the Director asked stands, composed by the gateway: its step, why it did not get through, and whether nothing takes it up (`held`). */
export type Updating = Schemas["Updating"];
/** What waits in the instance's draft (GET /instance/draft): the subjects of the gestures not published yet, a publication asked, and
 * how the last one went (`outcome`). */
export type Waiting = Schemas["debussy__instance__service__Waiting"];

/** Where the instance's folder stands against the branch it follows (GET /instance/repository); `gap` is the domain's rule of the pill. */
export type InstanceRepository = Schemas["InstanceRepository"];
/** What waits for the Director, with its act. */
export type Attention = Schemas["Attention"];
export type AttentionAct = NonNullable<Attention["act"]>;
/** A field of `debussy.toml` that differs between what runs and the file. */
export type Change = Schemas["Change"];
/** Where the restart and update cycle is (nothing, asked, going, done, failed), with its kind and times: the domain says it, the page
 * draws it. An update says its `target` (the version an installed Debussy goes to) and its `stage` (preparing, ready, switching) while it goes;
 * its pin is a pull request merged before the cycle is asked (card 331, T7), which `pin` and the stage `pinning` no longer say. */
export type Phase = Required<Schemas["Phase"]>;
/** Where the instance stands in its setup (GET /instance/setup): seven steps, the next one, whether the region shows (ADR 0117). */
export type InstanceSetup = Schemas["Setup"];
export type InstanceSetupStep = Schemas["SetupStep"];
/** A session of the instance. */
export type InstanceSession = Schemas["SessionView"];
/** The instance's steward as the assignments say it (GET /assignments/instance-steward): its key names its persona. */
export type InstanceSteward = Schemas["AssignmentDetail"];
/** What starting a session of the instance returns (POST /instance/sessions). */
export type InstanceTold = Schemas["Told"];
/** The console's shortcuts the instance chooses (`[shortcuts]` of its debussy.toml, read at each ask), or why they do not read. */
export type InstanceShortcuts = Schemas["Shortcuts"];
export type InstanceArtifactsFirst = Schemas["ArtifactsFirst"];
/** A command of the console as a session of the instance is told it, to edit the shortcuts. */
export type InstanceConsoleCommand = Schemas["ConsoleCommand"];

/** An extension the instance declares, and how it loaded at start (ADR 0057): `loaded`, `off`, `absent` or `failed`, and why. */
export type InstanceExtension = Schemas["Extension"];

/** How the Director is shown in a conversation: their name, and whether they have an image (GET /api/director/avatar). */
export type InstanceLogins = Schemas["Logins"];
export type InstanceInvited = Schemas["Invited"];
export type InstanceLogin = Schemas["LoginLine"];
export type DirectorPersona = Schemas["Persona"];

export interface Fact { label: string; value: string; mono?: boolean; changed?: boolean }

/** How many versions Debussy is behind, in words. */
export function updateLag(c: UpdateCheck, { t }: Tongue): string {
  return t("instance.update.lagVersion", { n: c.behind.length });
}

/** What a check says: up to date, N versions behind, or nothing published yet; on the nightly channel, it says so. */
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

/** The attention's element that says the ledger and the code are at odds, if there is one: its words are the domain's, shown as they come. */
export const ledgerMismatch = (u: Pick<Upkeep, "attention"> | null | undefined): Attention | null =>
  u?.attention.find((a) => a.kind === "ledger_mismatch") ?? null;

/** The attention the header's pill takes up: nothing takes the requests (a dead `debussy start`) before a ledger at odds with the code, as the list orders them. */
export const instanceAlert = (u: Pick<Upkeep, "attention"> | null | undefined): Attention | null =>
  u?.attention.find((a) => a.kind === "no_taker") ?? ledgerMismatch(u);

/** The tone of the header's pill: an alert (`instanceAlert`: a dead start, a ledger at odds with the code) is bad, whatever the check of the versions says. */
export const instancePillTone = (verdict: Tone | null | undefined, mismatch: Attention | null): Tone => (mismatch ? "bad" : (verdict ?? "neutral"));

/** What Debussy's lag is, said in the header's pill; null: nothing to say (up to date, nothing published, not checked yet). */
export function updatePill(c: UpdateCheck | null | undefined, tongue: Tongue): string | null {
  const { t } = tongue;
  if (!c?.behind.length) return null;
  return t("instance.update.pillTag", { latest: c.latest });
}

/** A stop on the track of versions: the running one, those above, or how many are skipped. */
export interface TrackStop { label: string; at: "running" | "behind" | "skipped" }

/** The track of versions: the running one then those above; past three, the first, how many between, the last. */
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

/** The name the console shows: the instance's, or « Debussy » when it runs bare. */
export const displayName = (a: About | null | undefined): string => a?.instance?.name ?? "Debussy";

/** The letter that stands for the icon when the instance has none (or it does not load). */
export const instanceInitial = (a: About | null | undefined): string => displayName(a).trim().charAt(0).toUpperCase() || "D";

/** The query that names an icon: its path and the instance's version, and `stamp` once the console has written it over (same path, new
 * file). */
const iconQuery = (i: Instance, stamp: number): string => `v=${encodeURIComponent(`${i.icon}@${i.version}`)}${stamp ? `&t=${stamp}` : ""}`;

/** The address of the instance's icon (served by the gateway from its folder), which changes with it; null: no icon. */
export function instanceIconUrl(i: Instance | null | undefined, stamp = 0): string | null {
  return i?.icon ? `/api/instance/icon?${iconQuery(i, stamp)}` : null;
}

/** The console's favicon: drawn by the gateway from the instance's icon, else Debussy's own. */
export function instanceFaviconUrl(i: Instance | null | undefined, stamp = 0): string {
  return i?.icon ? `/api/instance/favicon?${iconQuery(i, stamp)}` : "/debussy.svg";
}

/** The console's brand: the instance's name and icon, with « Debussy » under it; « Debussy », its console, when it runs bare. */
export function instanceBrand(a: About | null | undefined, stamp = 0): Brand {
  return a?.instance ? { name: a.instance.name, logo: instanceIconUrl(a.instance, stamp), by: "Debussy" } : { name: "Debussy", logo: null, by: "console" };
}

/** The tab's title: the page's, then whom the console runs for, behind what awaits the Director when something does (`(3) Accueil · Démo`). */
export function instanceTitle(page: string | null | undefined, a: About | null | undefined, hand?: number | null): string {
  const name = displayName(a);
  const title = page && page !== name ? `${page} · ${name}` : name;
  return hand ? `(${hand}) ${title}` : title;
}

/** The Product's GitHub page. */
export const instanceProductUrl = (product: string): string => `https://github.com/${product}`;

/** Where Debussy runs from, in a word: a checkout, or installed (and the version its instance pins). */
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

/** How an update is at, in a word, by the stage its cycle says. */
const STAGE_WORDS: Record<string, MessageKey> = {
  preparing: tk("instance.last.stage.preparing"), ready: tk("instance.last.stage.ready"), switching: tk("instance.last.stage.switching"),
};

/** How the cycle goes, in a line; null: nothing yet. `ago` says since when (utils/format.ts, at the page's time). */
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

/** The versions an installed Debussy may be updated to, the last the default: those its channel offers above the running one. A checkout
 * and a dev instance update by their commits, which is no choice. */
export const instanceVersions = (a: About | null | undefined, u: UpdateCheck | null | undefined): string[] =>
  a?.updatable && !a.checkout && u ? [...u.behind] : [];

/** A restart (or an update) is asked or going on: its button waits. */
export const instanceBusy = (u: Upkeep | null | undefined, kind: Transition["kind"]): boolean => {
  if (!u) return false;
  if (kind === "update") return !!u.update && u.update.step !== "done" && !u.update.reason && !u.update.held;   // held waits for a `debussy start`: the buttons stay live (the refusal says why)
  return (u.phase.state === "asked" || u.phase.state === "going") && u.phase.kind === kind;
};

/** The label and icon of an act's button; `confirm`: the confirmation's label when the act wants one (it restarts everything). */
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

/** The agents a connector line cites, each once, in the order the domain gave them (a line has a few servers, each with its agents). */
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

/** Where the act `connectors` leads: the page of the connectors, on the row of the first server the line names. */
export const connectorsPath = (a: Attention | undefined): string =>
  `/library/connectors${a?.connectors[0] ? `#mcp-${a.connectors[0].server}` : ""}`;

/** An act the Director clicks and the gateway may refuse for want of a taker. */
export type RefusedAct = "update" | "restart" | "publish";
const REFUSED: Record<RefusedAct, { said: MessageKey; kept: MessageKey }> = {
  update: { said: tk("instance.refused.update"), kept: tk("instance.refused.nothingWritten") },
  restart: { said: tk("instance.refused.restart"), kept: tk("instance.refused.nothingWritten") },
  publish: { said: tk("instance.refused.publish"), kept: tk("instance.refused.draftKept") },
};

/** What the console says when the gateway refuses an act with `NO_TAKER` (nothing takes the requests: the loop of `debussy start` is dead), in its own words and not the gateway's; null for any other error. */
export function instanceRefusal(e: unknown, act: RefusedAct, { t, label }: Tongue): string | null {
  if (errorCode(e) !== "NO_TAKER") return null;
  return `${label(REFUSED[act].said)} ${t("instance.refused.then")} ${label(REFUSED[act].kept)}`;
}

/** A restart or an update seen from the page: asked, going (taken: the gateway still answers), down (it no longer does: only the console
 * sees that), back (the phase is done or failed). */
export interface Transition { kind: "restart" | "update"; phase: "asked" | "going" | "down" | "back" }

/** An update's steps, in the order it goes through them: the index of the step each `Updating.step` is at (`asked` is still the publication). */
const STEP_AT: Record<Updating["step"], number> = { asked: 0, publishing: 0, aligning: 1, preparing: 2, ready: 3, switching: 4, done: 5 };
/** The step a reason names, when it is not the one the update stands at (a publication that conflicts or fails is the first; an alignment refused, the second). */
const REASON_AT: Partial<Record<Updating["reason"], number>> = { conflict: 0, failed: 0, align_refused: 1 };

/** A transition's steps, each done, going on, held (an update nothing takes up), to come or (an update that did not get through) failed.
 * A restart's: asked, going, back. An update's six: publication, alignment, preparation, ready, switch, done, from its `update` field;
 * a checkout's update (no target) has no pin, so no publication or alignment. Down (the gateway no longer answers) is at the switch at least,
 * whatever the last step read. */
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
  const first = update && !update.target ? 2 : 0;   // a checkout's update starts at its preparation
  const step = update ? STEP_AT[update.step] : 0;
  const bad = update?.reason ? (REASON_AT[update.reason] ?? step) : -1;
  const at = (tr.phase === "back" || update?.step === "done") && !update?.reason ? labels.length : tr.phase === "down" ? Math.max(step, 4) : step;
  return labels.map((label, i): { label: string; state: "done" | "now" | "held" | "todo" | "bad" } => ({ label, state: i === bad ? "bad" : bad >= 0 ? (i < bad ? "done" : "todo") : i < at ? "done" : i === at ? (update?.held ? "held" : "now") : "todo" })).slice(first);
}

/** A transition's title. */
export function instanceTransitionTitle(tr: Transition, update: Updating | null | undefined, { t }: Tongue): string {
  if (tr.kind === "restart") return tr.phase === "back" ? t("instance.transition.restartBack") : t("instance.transition.restarting");
  const target = update?.target ?? "";
  if (update?.reason) return t("instance.transition.failedTo", { target, running: update.running });
  if (tr.phase === "back") return t("instance.transition.updateBack");
  if (update?.held) return t("instance.transition.held", { target });
  return target ? t("instance.transition.updatingTo", { target }) : t("instance.transition.updating");
}

/** The transition followed after a read of the upkeep: `prev` the former one, `u` what the gateway says (null: it does not answer).
 * A restart goes by its phase (asked, going); an update by its own field `update`, composed by the gateway, which says `asked` at the click
 * whatever the former cycle was. No answer in between: down. An answer that is no longer under way (the restart done or failed, the update
 * done or failed, or gone): back. What was over before the page followed it is not followed. */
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

/** The Raccourcis page's own command: save what its fields say (⌘S, even in a field). */
export const SHORTCUTS_COMMANDS: PageCommands = { page: tk("instance.shortcuts"), list: [
  { id: "shortcuts.save", label: tk("instance.commands.save"), icon: "i-lucide-save", keys: ["meta+s"] },
] };

/** Names and literals that are no words, shown as they are in every language (the file, the engine, the grammar's examples). */
export const INSTANCE_FILE = "debussy.toml";
export const ENGINE_NAME = "Debussy";
export const BOARD_FILE = "boards/<id>.toml";
export const SHORTCUTS_TABLE = "debussy.toml · [shortcuts]";
export const SHORTCUT_EXAMPLES = { one: "? · / · u · escape · f5", chord: "meta+k · ctrl+alt+b · shift+a", two: "g s", several: "meta+k, ?", meta: "meta", alt: "alt" } as const;

/** What a field of the Raccourcis page says for « no shortcut at all »; an empty field, the command's own keys. */
export const SHORTCUT_NONE = "aucun";

/** The instance's choice as the page's fields say it, by command id: its shortcuts separated by commas, or « aucun ». */
export const instanceShortcutDraft = (chosen: Readonly<Record<string, readonly string[]>>): Record<string, string> =>
  Object.fromEntries(Object.entries(chosen).map(([id, keys]) => [id, keys.join(", ") || SHORTCUT_NONE]));

/** The choice the fields say, for the gateway: a field left empty is no choice (the command keeps its own keys). */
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

/** The console's commands as a session of the instance is told them: their id, label, page and own keys. */
export const instanceShortcutCommands = (catalogue: readonly CatalogueEntry[]): InstanceConsoleCommand[] =>
  catalogue.map((e) => ({ id: e.id, label: e.label, page: e.page, keys: [...e.own] }));

/** What the instance chooses, in a line: how many commands, or none (the console's own keys), or why its tables do not read. */
export function instanceShortcutsSaid(s: InstanceShortcuts | null | undefined, { t }: Tongue): string {
  if (!s) return "";
  if (s.problem) return t("instance.shortcut.problem", { problem: s.problem });
  const n = Object.keys(s.chosen).length;
  return n ? t("instance.shortcut.chosen", { n }) : t("instance.shortcut.chosenNone");
}

/** What the steward's pill says of the instance's subjects: the sessions at work, and the messages waiting for them. */
export function stewardWork(sessions: readonly InstanceSession[]): { running: number; pending: number } {
  return {
    running: sessions.filter((s) => s.status === "running" || s.status === "starting").length,
    pending: sessions.reduce((n, s) => n + s.pending, 0),
  };
}

/** The pill's words: « à démarrer » until a subject has made the steward born, then what is at work, or that it rests. */
export function stewardText(sessions: readonly InstanceSession[], { t }: Tongue): string {
  if (!sessions.length) return t("instance.stewardPill.toStart");
  const { running, pending } = stewardWork(sessions);
  const parts = [running ? t("instance.stewardPill.running", { n: running }) : "", pending ? t("instance.stewardPill.pending", { n: pending }) : ""].filter(Boolean);
  return parts.length ? parts.join(" · ") : t("instance.stewardPill.rest");
}

/** The Extensions page, at the sidebar's foot beside the Instance: the extensions the instance declares, and the conversation with its agent. */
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

/** How an extension's state is said, and its tone. */
export const extensionState = (e: Pick<InstanceExtension, "state">, { label }: Tongue): { label: string; tone: Tone } => {
  const s = EXTENSION_STATES[e.state];
  return { label: label(s.label), tone: s.tone };
};

/** What an extension's card says it is: where it stands, and, when it is not loaded as declared, why. */
export function extensionWhy(e: InstanceExtension, { t }: Tongue): string {
  if (e.why) return e.why;
  return e.state === "off" ? t("instance.extension.offWhy") : "";
}

/** The suggestions of a conversation, by the state of the extension it is about (a question the Director may put as it is). */
export function extensionSuggestions(e: InstanceExtension | null, { t }: Tongue): string[] {
  if (!e) return [t("instance.extension.suggestGeneral1"), t("instance.extension.suggestGeneral2")];
  if (e.state === "loaded") return [t("instance.extension.suggestLoaded1"), t("instance.extension.suggestLoaded2")];
  if (e.state === "off") return [t("instance.extension.suggestOff1"), t("instance.extension.suggestOff2")];
  return [t("instance.extension.suggestOther1"), t("instance.extension.suggestOther2")];
}

/** What the extensions are, in a line: how many, and how many are loaded. */
export function instanceExtensionsSaid(es: readonly InstanceExtension[], { t }: Tongue): string {
  if (!es.length) return t("instance.extension.none_said");
  const loaded = es.filter((e) => e.state === "loaded").length;
  return `${t("instance.extension.declared", { n: es.length })} · ${t("instance.extension.loadedCount", { n: loaded })}`;
}

/** What a restart would apply, said for the Extensions page's banner (what the domain counts as changed since the start); "" when nothing waits for it. */
export function instanceExtensionsRestart(u: Pick<Upkeep, "changed" | "changes"> | null | undefined, tongue: Tongue): string {
  const { t } = tongue;
  if (!u?.changed) return "";
  return u.changes.map((c) => changeSaid(c, tongue)).join(" · ") || t("instance.extension.restartChanges");
}
