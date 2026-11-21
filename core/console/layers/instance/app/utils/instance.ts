// The instance's pure model in the console: the shapes the gateway returns (GET /instance, /instance/update, /instance/upkeep),
// generated from its contract, and what the Instance page says of them. What waits for the Director (`attention`)
// and what a restart would change (`changes`) are computed by the domain; here, only words and shapes. Without Vue or Nuxt.
import type { Schemas } from "~/utils/gateway.gen";
import type { CatalogueEntry, Destination, PageCommands } from "~/utils/keys";
import type { Brand, NavItem } from "~/utils/nav";
import { tk } from "../../../../app/utils/i18n.ts";
import type { Tone } from "~/utils/tone";

/** An instance's definition (its `debussy.toml`), the same for everyone who runs it. */
export type Instance = Schemas["Instance"];
/** What runs: Debussy's version, the checkout it runs from (null: installed), the instance (null: bare), its state, its mode on this
 * machine (`dev`: the checkout of Debussy a dev instance runs from, null in production; kept in the ledger, not in the definition),
 * and whether the console may update it (`updatable`). */
export type About = Schemas["About"];
/** Debussy's versions above the running one: its published tags, or (`by: "commit"`, a dev instance) the commits of the branch its
 * checkout follows. */
export type UpdateCheck = Schemas["UpdateCheck"];
/** The instance's upkeep (GET /instance/upkeep): its sessions, its definition and what changed in it, the phase of the restart and
 * update cycle, the pause, the Product, and what waits for the Director. */
export type Upkeep = Omit<Schemas["UpkeepState"], "phase"> & { phase: Phase };
/** What waits for the Director, with its act. */
export type Attention = Schemas["Attention"];
export type AttentionAct = NonNullable<Attention["act"]>;
/** A field of `debussy.toml` that differs between what runs and the file. */
export type Change = Schemas["Change"];
/** Where the restart and update cycle is (nothing, asked, going, done, failed), with its kind and times: the domain says it, the page
 * draws it. An update says its `target` (the version an installed Debussy goes to) and its `stage` (preparing, ready, switching,
 * pinning) while it goes, and `pin` when it went through but its pin could not be pushed. */
export type Phase = Required<Schemas["Phase"]>;
/** A session of the instance. */
export type InstanceSession = Schemas["SessionView"];
/** The instance's steward as the assignments say it (GET /assignments/instance-steward): its key names its persona. */
export type InstanceSteward = Schemas["AssignmentDetail"];
/** What starting a session of the instance returns (POST /instance/sessions). */
export type InstanceTold = Schemas["Told"];
/** The console's shortcuts the instance chooses (`[shortcuts]` of its debussy.toml, read at each ask), or why they do not read. */
export type InstanceShortcuts = Schemas["Shortcuts"];
/** A command of the console as a session of the instance is told it, to edit the shortcuts. */
export type InstanceConsoleCommand = Schemas["ConsoleCommand"];

/** An extension the instance declares, and how it loaded at start (ADR 0057): `loaded`, `off`, `absent` or `failed`, and why. */
export type InstanceExtension = Schemas["Extension"];

/** How the Director is shown in a conversation: their name, and whether they have an image (GET /api/director/avatar). */
export type DirectorPersona = Schemas["Persona"];

export interface Fact { label: string; value: string; mono?: boolean; changed?: boolean }

/** How many versions (or commits, for a dev instance) Debussy is behind, in words. */
export function updateLag(c: UpdateCheck): string {
  const n = c.behind.length;
  return `${n} ${c.by === "commit" ? "commit" : "version"}${n > 1 ? "s" : ""}`;
}

/** What a check says: up to date, N versions (or commits) behind, or nothing published yet; on the nightly channel, it says so. */
export function updateVerdict(c: UpdateCheck): { tone: Tone; text: string } {
  if (c.latest === null) return { tone: "neutral", text: "Aucune version de Debussy n'est encore publiée." };
  if (c.by === "commit") {
    if (c.up_to_date) return { tone: "ok", text: `À jour avec ${c.source} (${c.latest}).` };
    return { tone: "warn", text: `${updateLag(c)} en retard sur ${c.source} (dernier : ${c.latest}).` };
  }
  const on = c.channel === "nightly" ? ", nightlies comprises" : "";
  if (c.up_to_date) return { tone: "ok", text: `À jour (dernière version${on} : ${c.latest}).` };
  return { tone: "warn", text: `${updateLag(c)} en retard${on} : ${c.behind.join(", ")}.` };
}

/** The version of Debussy that runs: its package's, and from a checkout the commit (`0.1.0+4853a38`), which a dev instance moves by.
 * Given the last check by tag, the version it counts from is the one said, so that a page never shows two (`About` is read once, the
 * check is read again: after an update, the second is the newer). */
export function debussyVersion(a: About, u?: UpdateCheck | null): string {
  if (a.commit) return `${a.debussy}+${a.commit}`;
  return u?.by === "tag" ? u.running : a.debussy;
}

/** The attention's element that says the ledger and the code are at odds, if there is one: its words are the domain's, shown as they come. */
export const ledgerMismatch = (u: Pick<Upkeep, "attention"> | null | undefined): Attention | null =>
  u?.attention.find((a) => a.kind === "ledger_mismatch") ?? null;

/** The tone of the header's pill: a ledger at odds with the code is bad, whatever the check of the versions says. */
export const instancePillTone = (verdict: Tone | null | undefined, mismatch: Attention | null): Tone => (mismatch ? "bad" : (verdict ?? "neutral"));

/** What Debussy's lag is, said in the header's pill; null: nothing to say (up to date, nothing published, not checked yet). */
export function updatePill(c: UpdateCheck | null | undefined): string | null {
  if (!c?.behind.length) return null;
  return c.by === "commit" ? `${updateLag(c)} à tirer` : `Debussy ${c.latest} disponible`;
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

/** The word set on the console's brand: « dev » for a dev instance, nothing otherwise. */
export const instanceTag = (a: About | null | undefined): string | undefined => (a?.dev ? "dev" : undefined);

/** What the instance's link says under its name: Debussy's lag when behind; else, for a dev instance, the commit its checkout runs
 * (`About.commit`; nothing when git does not answer: never a made-up number), otherwise Debussy's version. */
export function instanceHint(a: About | null | undefined, u: UpdateCheck | null | undefined): string {
  if (u?.behind.length) return `${updateLag(u)} de Debussy en retard`;
  if (a?.dev) return a.commit ?? "";
  return a ? `Debussy ${debussyVersion(a, u)}` : "Debussy";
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

/** The tab's title: the page's, then whom the console runs for; before it, a dev instance's tag. */
export function instanceTitle(page: string | null | undefined, a: About | null | undefined): string {
  const name = displayName(a);
  const tag = instanceTag(a);
  const title = page && page !== name ? `${page} · ${name}` : name;
  return tag ? `[${tag}] ${title}` : title;
}

/** The Product's GitHub page. */
export const instanceProductUrl = (product: string): string => `https://github.com/${product}`;

/** Where Debussy runs from, in a word: a dev instance's checkout, a checkout, or installed (and the version its instance pins). */
export function instanceEngine(a: About): string {
  if (a.dev) return "instance de dev";
  if (a.checkout) return "checkout";
  return a.pinned ? `installé, épinglé sur v${a.pinned}` : "installé";
}

/** The definition's facts (the file as it is now, else what runs), the changed fields marked. */
export function instanceDefinitionFacts(i: Instance, changes: readonly Change[] = []): Fact[] {
  const changed = new Set(changes.map((c) => c.field));
  return [
    { label: "Nom", value: i.name, changed: changed.has("name") },
    { label: "Id", value: i.id, mono: true, changed: changed.has("id") },
    { label: "Version", value: i.version, mono: true, changed: changed.has("version") },
    { label: "Product", value: i.product ?? "", mono: true, changed: changed.has("product") },
    { label: "Icône", value: i.icon ?? "", mono: true, changed: changed.has("icon") },
    { label: "Ports (debussy.toml)", value: `gateway ${i.ports.gateway} · console ${i.ports.console}`, mono: true, changed: changed.has("ports") },
  ];
}

/** How an update is at, in a word, by the stage its cycle says. */
const STAGE_WORDS: Record<string, string> = { preparing: "préparation", ready: "prête", switching: "bascule", pinning: "épingle" };

/** How the cycle goes, in a line; null: nothing yet. `ago` says since when (utils/format.ts, at the page's time). */
export function instanceLastRestart(p: Phase | null | undefined, ago: (iso: string) => string): { tone: Tone; text: string } | null {
  if (!p || p.state === "nothing" || !p.kind) return null;
  const [what, e] = p.kind === "update" ? ["Mise à jour", "e"] : ["Redémarrage", ""];
  if (p.state === "asked" || p.state === "going" || !p.done_at) {
    const to = p.kind === "update" && p.target ? ` vers ${p.target}` : "";
    const at = p.stage ? ` (${STAGE_WORDS[p.stage]})` : "";
    return { tone: "active", text: `${what}${to} en cours${at}, demandé${e} ${ago(p.asked_at)}` };
  }
  if (p.state === "failed") return { tone: "bad", text: `${what} échoué${e} ${ago(p.done_at)}${p.why ? ` : ${p.why}` : ""}` };
  if (p.kind !== "update") return { tone: "ok", text: `Redémarré ${ago(p.done_at)}` };
  const done = `Mis à jour ${ago(p.done_at)}, Debussy ${p.debussy}`;
  return p.pin ? { tone: "warn", text: `${done} ; l'épingle n'est pas poussée : ${p.pin}` } : { tone: "ok", text: done };
}

/** The versions an installed Debussy may be updated to, the last the default: those its channel offers above the running one. A checkout
 * and a dev instance update by their commits, which is no choice. */
export const instanceVersions = (a: About | null | undefined, u: UpdateCheck | null | undefined): string[] =>
  a?.updatable && !a.checkout && u?.by === "tag" ? [...u.behind] : [];

/** A restart (or an update) is asked or going on: its button waits. */
export const instanceBusy = (u: Upkeep | null | undefined, kind: Transition["kind"]): boolean =>
  !!u && (u.phase.state === "asked" || u.phase.state === "going") && u.phase.kind === kind;

/** The label and icon of an act's button; `confirm`: the confirmation's label when the act wants one (it restarts everything). */
export function instanceActButton(act: AttentionAct): { label: string; icon: string; confirm?: string } | null {
  switch (act) {
    case "restart": return { label: "Redémarrer pour l'appliquer", icon: "i-lucide-rotate-cw", confirm: "Confirmer le redémarrage" };
    case "update": return { label: "Mettre à jour Debussy", icon: "i-lucide-download", confirm: "Confirmer la mise à jour et le redémarrage" };
    case "start": return { label: "Nouvelle session", icon: "i-lucide-message-square-plus" };
    case "open": return { label: "Voir la session", icon: "i-lucide-arrow-right" };
    default: return null;
  }
}

/** A restart or an update seen from the page: asked, going (taken: the gateway still answers), down (it no longer does: only the console
 * sees that), back (the phase is done or failed). */
export interface Transition { kind: "restart" | "update"; phase: "asked" | "going" | "down" | "back" }

/** An update's stages, in the order its cycle goes through them (`Phase.stage`): the index of the step each is at. */
const STAGE_AT: Record<string, number> = { preparing: 0, ready: 1, switching: 2, pinning: 3 };

/** A transition's steps, each done, going on, to come or (an update that failed, in its preparation) failed. An update's steps are those of
 * its cycle: preparation, ready, switch, and for an installed Debussy (it has a `target`) the pin pushed once up; `phase` says which one it is
 * at. Down (the gateway no longer answers) is at the switch at least, whatever the last stage read. */
export function instanceTransitionSteps(t: Transition, phase?: Phase | null): { label: string; state: "done" | "now" | "todo" | "bad" }[] {
  if (t.kind === "restart") {
    const at = { asked: 0, going: 1, down: 1, back: 3 }[t.phase];
    return ["Demandé", "Arrêt et relance de la passerelle et de la console", "Revenu"].map((label, i) => ({ label, state: i < at ? "done" : i === at ? "now" : "todo" }));
  }
  const installed = !!phase?.target;
  const labels = [
    installed ? "Préparation : épingle, paquets, console à côté" : "Préparation : git pull, uv sync, console à côté",
    "Prête", "Bascule sur le nouveau code", ...(installed ? ["Épingle poussée"] : []), "Réussie",
  ];
  if (t.phase === "back" && phase?.state === "failed") return labels.map((label, i) => ({ label, state: i === 0 ? "bad" : "todo" }));
  const stage = phase?.kind === "update" ? (STAGE_AT[phase.stage] ?? 0) : 0;
  const at = t.phase === "back" ? labels.length : t.phase === "down" ? Math.max(stage, 2) : stage;
  return labels.map((label, i) => ({ label, state: i < at ? "done" : i === at ? "now" : "todo" }));
}

/** A transition's title. */
export function instanceTransitionTitle(t: Transition, phase?: Phase | null): string {
  if (t.kind === "restart") return t.phase === "back" ? "Debussy est revenu" : "Redémarrage de Debussy";
  if (t.phase === "back") return phase?.state === "failed" ? "La mise à jour a échoué : Debussy tourne comme avant" : "Debussy est revenu après sa mise à jour";
  return phase?.kind === "update" && phase.target ? `Mise à jour de Debussy vers ${phase.target}` : "Mise à jour de Debussy";
}

/** The transition followed after a read of the upkeep: `prev` the former one, `u` what the gateway says (null: it does not answer).
 * Nothing under way and no answer: nothing; the phase asked, then going; no answer in between: down; an answer whose phase is no longer
 * asked or going (done, or failed): back. */
export function nextInstanceTransition(prev: Transition | null, u: Upkeep | null): Transition | null {
  if (u === null) return prev && prev.phase !== "back" ? { ...prev, phase: "down" } : prev;
  const p = u.phase;
  if ((p.state === "asked" || p.state === "going") && p.kind) return { kind: p.kind, phase: prev?.phase === "down" && p.state === "going" ? "down" : p.state };
  return prev && prev.phase !== "back" ? { ...prev, phase: "back" } : prev;
}

/** The Instance Steward's entry, the last of the Opération section: the instance's sessions, where one talks to it. It is never the current page: `match` carries
 * a fragment, which no path has, so that the Instance at the sidebar's foot stays the one that is. Its command is named, the address being no id (`go.instance.steward`). */
export const INSTANCE_STEWARD_NAV: NavItem = { id: "instance-steward", to: "/instance#instance-sessions", match: "/instance#instance-sessions", label: "Instance Steward", icon: "i-lucide-bot-message-square", command: "go.instance.steward", keys: ["g m"] };

/** The Raccourcis page: the console's commands, their keys, and the instance's choice, edited (ADR 0031). */
export const SHORTCUTS_PAGE = { to: "/instance/shortcuts", label: "Raccourcis clavier", icon: "i-lucide-keyboard" } as const satisfies Destination;

/** The Raccourcis page's own command: save what its fields say (⌘S, even in a field). */
export const SHORTCUTS_COMMANDS: PageCommands = { page: tk("instance.shortcuts"), list: [
  { id: "shortcuts.save", label: tk("instance.commands.save"), icon: "i-lucide-save", keys: ["meta+s"] },
] };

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
export function instanceShortcutsSaid(s: InstanceShortcuts | null | undefined): string {
  if (!s) return "";
  if (s.problem) return `Les tables [shortcuts] ne se lisent pas : la console garde ses touches. ${s.problem}`;
  const n = Object.keys(s.chosen).length;
  return n ? `${n} commande${n > 1 ? "s" : ""} aux touches choisies par l'instance` : "Les touches de la console : l'instance n'en choisit aucune";
}

/** What the steward's pill says of the instance's subjects: the sessions at work, and the messages waiting for them. */
export function stewardWork(sessions: readonly InstanceSession[]): { running: number; pending: number } {
  return {
    running: sessions.filter((s) => s.status === "running" || s.status === "starting").length,
    pending: sessions.reduce((n, s) => n + s.pending, 0),
  };
}

/** The pill's words: « à démarrer » until a subject has made the steward born, then what is at work, or that it rests. */
export function stewardText(sessions: readonly InstanceSession[]): string {
  if (!sessions.length) return "à démarrer";
  const { running, pending } = stewardWork(sessions);
  const parts = [running ? `${running} en cours` : "", pending ? `${pending} en attente` : ""].filter(Boolean);
  return parts.length ? parts.join(" · ") : "au repos";
}

/** The Extensions page, at the sidebar's foot beside the Instance: the extensions the instance declares, and the conversation with its agent. */
export const EXTENSIONS_NAV: NavItem = { id: "extensions", to: "/extensions", match: "/extensions", label: "Extensions", icon: "i-lucide-puzzle", keys: ["g x"] };

const EXTENSION_STATES: Record<InstanceExtension["state"], { label: string; tone: Tone }> = {
  loaded: { label: "chargée", tone: "ok" },
  off: { label: "éteinte", tone: "neutral" },
  absent: { label: "absente", tone: "warn" },
  failed: { label: "en faute", tone: "bad" },
};

/** How an extension's state is said, and its tone. */
export const extensionState = (e: Pick<InstanceExtension, "state">) => EXTENSION_STATES[e.state];

/** What an extension's card says it is: where it stands, and, when it is not loaded as declared, why. */
export function extensionWhy(e: InstanceExtension): string {
  if (e.why) return e.why;
  return e.state === "off" ? "Éteinte dans debussy.toml (enabled = false)." : "";
}

/** The suggestions of a conversation, by the state of the extension it is about (a question the Director may put as it is). */
export function extensionSuggestions(e: InstanceExtension | null): string[] {
  if (!e) return ["Quelles extensions existent ?", "Installer une extension"];
  if (e.state === "loaded") return ["Éteins-la", "Que fait-elle ?"];
  if (e.state === "off") return ["Active-la", "Que fait-elle ?"];
  return ["Pourquoi est-elle dans cet état ?", "Répare-la"];
}

/** What the extensions are, in a line: how many, and how many are loaded. */
export function instanceExtensionsSaid(es: readonly InstanceExtension[]): string {
  if (!es.length) return "aucune déclarée";
  const loaded = es.filter((e) => e.state === "loaded").length;
  return `${es.length} déclarée${es.length > 1 ? "s" : ""} · ${loaded} chargée${loaded > 1 ? "s" : ""}`;
}

/** What a restart would apply, said for the Extensions page's banner (what the domain counts as changed since the start); "" when nothing waits for it. */
export function instanceExtensionsRestart(u: Pick<Upkeep, "changed" | "changes"> | null | undefined): string {
  if (!u?.changed) return "";
  return u.changes.map((c) => `${c.field} : ${c.running ?? "—"} → ${c.defined ?? "—"}`).join(" · ") || "les changements de debussy.toml";
}
