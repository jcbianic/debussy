// The console's keyboard (ADR 0031), without Vue or Nuxt: its commands, the keys bound to each (its own, or those the instance chooses in
// its debussy.toml, `[shortcuts]`, read and normalized by the domain at each ask), and what Nuxt UI's defineShortcuts and UKbd read. One
// keymap for the whole console: the layout resolves it and binds it once (useKeymap); the palette lists it, the Raccourcis page lists
// every command of every page (`keyCatalogue`). Tested by `pnpm test`.
//
// A shortcut, as the domain normalizes it: a key and its modifiers (`meta+k`, `?`, `ctrl+alt+b`; meta is ⌘ on macOS, Ctrl elsewhere)
// or two plain keys one after the other (`g s`).

import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
/** Where a command is shown in the palette: a view or a step of the page shown, going to a page, a gesture of the console. */
export type CommandGroup = "page" | "go" | "console";

/** A command as it is declared: `id`, stable, how the instance names it to choose its keys (`go.sessions`); `label`, a message key
 * (`tk("…")`); `keys`, those bound to it unless the instance chooses others. A page declares its own in its meta (`definePageMeta({ commands })`),
 * and gives them their acts while it is shown (useCommands). */
export interface CommandSpec { id: string; label: MessageKey; icon?: string; keys?: readonly string[] }

/** A command as the console shows it: its label said in the reader's language. */
export type Said<T extends { label: MessageKey }> = Omit<T, "label"> & { label: string };

/** What a page declares of its commands: its name (a message key), as the Raccourcis page says it, and the commands. */
export interface PageCommands { page: MessageKey; list: readonly CommandSpec[] }

/** What an extension's console layer declares (`extensionCommands`): a command like the console's own, its label a key of the extension's catalogue (`tk`). */
export type ExtensionCommandSpec = CommandSpec;

/** Something the console does on request, now: a command with its group and its act. */
export interface Command extends Said<CommandSpec> { group: CommandGroup; run: () => void }

/** A command and the keys it answers to now. */
export interface BoundCommand extends Command { keys: readonly string[] }

/** A page the console goes to: an entry of the sidebar, a tab, a page apart; `keys`: the shortcut that goes there by default; `command`:
 * the id of its command, when it is not its address (a page that moved keeps the id the instance's `[shortcuts]` already name). */
export interface Destination { to: string; label: string; icon?: string; keys?: readonly string[]; command?: string }

/** The command that goes to a page: its id is its address, dotted (`/observability/host`: `go.observability.host`), unless the
 * destination names its command. */
export const goId = (to: string): string => ["go", ...to.split("/").filter(Boolean)].join(".");

export const goCommand = (d: Destination, go: (to: string) => void): Command =>
  ({ id: d.command ?? goId(d.to), label: d.label, group: "go", icon: d.icon, keys: d.keys, run: () => go(d.to) });

/** The console's own gestures: the layout gives each its act, or none when it has nothing to do on this page. `thread.next` / `thread.prev` (j / k)
 * serve two readings: the panel of the conversations when it is open, else the page's own act (the artifact's margin threads), which the layout takes
 * from `useCommands`; no page names them in its meta. */
export const CONSOLE_COMMANDS = {
  palette: { label: tk("shell.commands.palette"), icon: "i-lucide-command", keys: ["meta+k", "?"] },
  search: { label: tk("shell.commands.search"), icon: "i-lucide-search", keys: ["/"] },
  newCard: { label: tk("shell.commands.newCard"), icon: "i-lucide-plus", keys: ["c"] },
  "draft.publish": { label: tk("shell.commands.publishDraft"), icon: "i-lucide-git-pull-request", keys: [] },
  "evolution.ask": { label: tk("shell.commands.askEvolution"), icon: "i-lucide-sprout", keys: [] },
  hub: { label: tk("shell.commands.hub"), icon: "i-lucide-moon", keys: ["g l"] },
  up: { label: tk("shell.commands.up"), icon: "i-lucide-corner-left-up", keys: ["u"] },
  sidebar: { label: tk("shell.commands.sidebar"), icon: "i-lucide-panel-left", keys: ["meta+b"] },
  rail: { label: tk("shell.commands.rail"), icon: "i-lucide-panel-right", keys: ["meta+shift+b"] },
  "thread.next": { label: tk("shell.commands.threadNext"), icon: "i-lucide-chevron-down", keys: ["j"] },
  "thread.prev": { label: tk("shell.commands.threadPrev"), icon: "i-lucide-chevron-up", keys: ["k"] },
} as const satisfies Record<string, Omit<CommandSpec, "id">>;
export type ConsoleCommandId = keyof typeof CONSOLE_COMMANDS;
const consoleGroup = (id: ConsoleCommandId): CommandGroup => (id === "up" ? "go" : "console");   // up goes to a page

/** Every gesture of the console, with its group, whether it has an act or not: what the catalogue lists. */
export const consoleSpecs = ({ label }: Tongue): (Said<CommandSpec> & { group: CommandGroup; id: ConsoleCommandId })[] =>
  (Object.keys(CONSOLE_COMMANDS) as ConsoleCommandId[]).map((id) => ({ id, ...CONSOLE_COMMANDS[id], label: label(CONSOLE_COMMANDS[id].label), group: consoleGroup(id) }));

/** The console's commands that have an act now, in their order. */
export const consoleCommands = (acts: Partial<Record<ConsoleCommandId, () => void>>, tongue: Tongue): Command[] =>
  consoleSpecs(tongue).flatMap((c) => { const run = acts[c.id]; return run ? [{ ...c, run }] : []; });

/** The commands an extension's console layer declares (in its app config, `extensionCommands`), with the group of the console's own gestures:
 * what the catalogue lists, whether the extension has given them an act yet or not. Their ids are the extension's own (`<name>.<verb>`). */
export const extensionSpecs = (declared: readonly ExtensionCommandSpec[], { label }: Tongue): (Said<CommandSpec> & { group: CommandGroup })[] =>
  declared.map((c) => ({ ...c, label: label(c.label), group: "console" as const }));

/** Those of them that have an act now (an extension gives them while its layer is up), in the order declared. */
export const extensionCommands = (declared: readonly ExtensionCommandSpec[], acts: Readonly<Record<string, (() => void) | undefined>>, tongue: Tongue): Command[] =>
  extensionSpecs(declared, tongue).flatMap((c) => { const run = acts[c.id]; return run ? [{ ...c, run }] : []; });

/** A page's commands that have an act now (those it gives while it is shown), in the order it declared them. */
export const pageCommands = (declared: PageCommands | undefined, acts: Readonly<Record<string, (() => void) | undefined>>, { label }: Tongue): Command[] =>
  (declared?.list ?? []).flatMap((c) => { const run = acts[c.id]; return run ? [{ ...c, label: label(c.label), group: "page" as const, run }] : []; });

/** Pages to go to (the sidebar's entries) with the keys that go there now, once the keymap resolved: what their tooltips show. */
export const navWithKeys = <T extends Destination>(pages: readonly T[], bound: readonly BoundCommand[]): T[] =>
  pages.map((p) => ({ ...p, keys: bound.find((c) => c.id === (p.command ?? goId(p.to)))?.keys ?? [] }));

/** The keymap: each command with its keys, the instance's when it chooses them (it may choose none), else its own, less those the
 * instance gives another command; a key two commands claim of their own goes to the first (the page's commands come first). */
export function keymap<T extends { id: string; keys?: readonly string[] }>(commands: readonly T[], chosen: Readonly<Record<string, readonly string[]>> = {}): (T & { keys: readonly string[] })[] {
  const theirs = new Set(commands.flatMap((c) => chosen[c.id] ?? []));
  const used = new Set<string>();
  return commands.map((c) => {
    const keys = (Object.hasOwn(chosen, c.id) ? chosen[c.id]! : (c.keys ?? []).filter((k) => !theirs.has(k))).filter((k) => !used.has(k));
    keys.forEach((k) => used.add(k));
    return { ...c, keys };
  });
}

/** A command of the catalogue: where it acts (`page`: a page's name; none, every page), its own keys and those that act. */
export interface CatalogueEntry { id: string; label: string; icon?: string; group: CommandGroup; page: string; own: readonly string[]; keys: readonly string[]; chosen: boolean }

/** Every command of the console, whatever the page shown: those of every page alike (`global`: where to go, the console's gestures) and
 * those of each page (`pages`, from their meta), each with its own keys and those that act where it acts, as the keymap resolves them
 * there. */
export function keyCatalogue(global: readonly (Said<CommandSpec> & { group: CommandGroup })[], pages: readonly PageCommands[],
  chosen: Readonly<Record<string, readonly string[]>>, { label }: Tongue): CatalogueEntry[] {
  const own = <T extends { keys?: readonly string[] }>(c: T) => ({ ...c, own: c.keys ?? [] });
  const entry = (c: Said<CommandSpec> & { group: CommandGroup; own: readonly string[]; keys: readonly string[] }, page = ""): CatalogueEntry =>
    ({ id: c.id, label: c.label, icon: c.icon, group: c.group, page, own: c.own, keys: c.keys, chosen: Object.hasOwn(chosen, c.id) });
  const everywhere = global.map(own);
  const listed = new Set<string>();   // pages of one name may carry the same command (a board's page and its configuration): it is listed once under that name
  return [
    ...keymap(everywhere, chosen).map((c) => entry(c)),
    ...pages.flatMap((p) => keymap([...p.list.map((c) => own({ ...c, label: label(c.label), group: "page" as const })), ...everywhere], chosen)
      .slice(0, p.list.length).map((c) => entry(c, label(p.page))).filter((e) => !listed.has(`${e.page}\0${e.id}`) && !!listed.add(`${e.page}\0${e.id}`))),
  ];
}

/** The catalogue in sections, as the Raccourcis page shows it: where to go, the console's gestures, then each page's commands. */
export function catalogueSections(entries: readonly CatalogueEntry[], { t }: Tongue): { title: string; entries: CatalogueEntry[] }[] {
  const pages = [...new Set(entries.filter((e) => e.page).map((e) => e.page))];
  return [
    { title: t("shell.palette.groups.go"), entries: entries.filter((e) => e.group === "go") },
    { title: t("shell.palette.groups.console"), entries: entries.filter((e) => e.group === "console") },
    ...pages.map((p) => ({ title: t("shell.keys.page", { page: p }), entries: entries.filter((e) => e.page === p) })),
  ].filter((s) => s.entries.length);
}

/** The key Nuxt UI's defineShortcuts reads for a shortcut: `meta_k`, `g-s`. */
export const shortcutKey = (k: string): string => (k.includes(" ") ? k.replace(" ", "-") : k.replaceAll("+", "_"));

/** A chord with ctrl, alt or meta acts even in a field being typed in; a plain key, or two, never. */
export const whileTyping = (k: string): boolean => k.split("+").slice(0, -1).some((m) => m !== "shift");

/** What the keymap says of a command it runs: its id and how it was asked, by a key or by the palette (ADR 0086). */
export interface CommandEvent { type: "command"; id: string; via: "key" | "palette" }

/** The command, which says what it is and how it was asked before it runs: `say` hears it (the console's events), the act is the same. */
export const announced = <T extends { id: string; run: () => void }>(command: T, via: CommandEvent["via"], say: (event: CommandEvent) => void): T =>
  ({ ...command, run: () => { say({ type: "command", id: command.id, via }); command.run(); } });

/** What defineShortcuts binds: every key of every command. `typingNow` says whether the focus is somewhere the Director types: a plain key
 * then does nothing, even where defineShortcuts lets it through (a `<select>` is no input to it; a chord still acts). */
export const shortcuts = (bound: readonly BoundCommand[], typingNow: () => boolean = () => false): Record<string, { handler: () => void; usingInput: boolean }> =>
  Object.fromEntries(bound.flatMap((c) => c.keys.map((k) => {
    const chord = whileTyping(k);
    return [shortcutKey(k), { handler: chord ? c.run : () => { if (!typingNow()) c.run(); }, usingInput: chord }];
  })));

/** Whether the event's target is somewhere the Director types: a field, a text area, a `contenteditable`. */
export const typing = (el: { tagName?: string; isContentEditable?: boolean } | null | undefined): boolean =>
  !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || !!el.isContentEditable);

/** The command a symbol key reaches under ⌥ (macOS) or AltGr (`ctrl+alt` with `AltGraph`), which `defineShortcuts` refuses (it drops any key made with ⌥; ADR 0031 D3, card 497):
 * a key of one character, neither letter nor digit, declared with no modifier (`{`, `]`, `?`). Only the case with ⌥ is read here: the case without it stays `defineShortcuts`', so nothing fires twice. */
export const symbolUnderAlt = (bound: readonly BoundCommand[], e: { key: string; altKey: boolean; ctrlKey: boolean; metaKey: boolean; altGraph: boolean }): BoundCommand | undefined => {
  if (!e.altKey || e.metaKey || (e.ctrlKey && !e.altGraph) || e.key.length !== 1) return undefined;
  return bound.find((c) => c.keys.some((k) => k === e.key && !/[\p{L}\p{N}+ ]/u.test(k)));
};

/** A shortcut's keys, as UKbd draws them one by one, a letter as on its keycap (`meta+k`: meta, K; `g s`: G, S); none for no shortcut. */
export const kbds = (k: string | undefined): string[] => (k ? k.split(/[+ ]/).map((key) => (key.length === 1 ? key.toUpperCase() : key)) : []);

/** The first shortcut of a command, as UKbd draws it: what a tooltip shows. */
export const commandKbds = (bound: readonly BoundCommand[], id: string): string[] => kbds(bound.find((c) => c.id === id)?.keys[0]);

/** The palette's groups, in this order, without the empty ones; each command with its first shortcut. */
export const PALETTE_GROUPS: Record<CommandGroup, MessageKey> = { page: tk("shell.palette.groups.page"), go: tk("shell.palette.groups.go"), console: tk("shell.palette.groups.console") };
/** A card the gateway's search found (`FoundCard` of the domain): what a palette row shows, no brief. */
export interface FoundCard { id: number; title: string; board: string; board_name: string; state: string; state_label: string; archived: boolean }
export interface PaletteItem { id: string; label: string; icon?: string; kbds: string[]; card?: number; prefix?: string; suffix?: string }
export interface PaletteGroup { id: CommandGroup | "cards"; label: string; items: PaletteItem[]; ignoreFilter?: true }
/** The commands, then (when a search found some) a last group of cards: `ignoreFilter`, so that the palette's fuzzy search does not filter again what
 * the domain matched (a card found by its brief stays); each a row `#number`, title, `board · state` (and « archived »). Without cards, the commands alone. */
export const paletteGroups = (bound: readonly BoundCommand[], { label }: Tongue, cards: readonly FoundCard[] = []): PaletteGroup[] => {
  const groups: PaletteGroup[] = (Object.keys(PALETTE_GROUPS) as CommandGroup[])
    .map((g) => ({ id: g, label: label(PALETTE_GROUPS[g]), items: bound.filter((c) => c.group === g).map((c) => ({ id: c.id, label: c.label, icon: c.icon, kbds: kbds(c.keys[0]) })) }))
    .filter((g) => g.items.length);
  if (!cards.length) return groups;
  const found = cards.map((c) => ({ id: `card:${c.id}`, card: c.id, prefix: `#${c.id}`, label: c.title, kbds: [], suffix: [c.board_name, c.state_label, ...(c.archived ? [label(tk("shell.palette.archived"))] : [])].join(" · ") }));
  return [...groups, { id: "cards", label: label(tk("shell.palette.groups.cards")), items: found, ignoreFilter: true }];
};
