
import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";
export type CommandGroup = "page" | "go" | "console";

export interface CommandSpec { id: string; label: MessageKey; icon?: string; keys?: readonly string[] }

export type Said<T extends { label: MessageKey }> = Omit<T, "label"> & { label: string };

export interface PageCommands { page: MessageKey; list: readonly CommandSpec[] }

export type ExtensionCommandSpec = CommandSpec;

export interface Command extends Said<CommandSpec> { group: CommandGroup; run: () => void }

export interface BoundCommand extends Command { keys: readonly string[] }

export interface Destination { to: string; label: string; icon?: string; keys?: readonly string[]; command?: string }

export const goId = (to: string): string => ["go", ...to.split("/").filter(Boolean)].join(".");

export const goCommand = (d: Destination, go: (to: string) => void): Command =>
  ({ id: d.command ?? goId(d.to), label: d.label, group: "go", icon: d.icon, keys: d.keys, run: () => go(d.to) });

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
const consoleGroup = (id: ConsoleCommandId): CommandGroup => (id === "up" ? "go" : "console");

export const consoleSpecs = ({ label }: Tongue): (Said<CommandSpec> & { group: CommandGroup; id: ConsoleCommandId })[] =>
  (Object.keys(CONSOLE_COMMANDS) as ConsoleCommandId[]).map((id) => ({ id, ...CONSOLE_COMMANDS[id], label: label(CONSOLE_COMMANDS[id].label), group: consoleGroup(id) }));

export const consoleCommands = (acts: Partial<Record<ConsoleCommandId, () => void>>, tongue: Tongue): Command[] =>
  consoleSpecs(tongue).flatMap((c) => { const run = acts[c.id]; return run ? [{ ...c, run }] : []; });

export const extensionSpecs = (declared: readonly ExtensionCommandSpec[], { label }: Tongue): (Said<CommandSpec> & { group: CommandGroup })[] =>
  declared.map((c) => ({ ...c, label: label(c.label), group: "console" as const }));

export const extensionCommands = (declared: readonly ExtensionCommandSpec[], acts: Readonly<Record<string, (() => void) | undefined>>, tongue: Tongue): Command[] =>
  extensionSpecs(declared, tongue).flatMap((c) => { const run = acts[c.id]; return run ? [{ ...c, run }] : []; });

export const pageCommands = (declared: PageCommands | undefined, acts: Readonly<Record<string, (() => void) | undefined>>, { label }: Tongue): Command[] =>
  (declared?.list ?? []).flatMap((c) => { const run = acts[c.id]; return run ? [{ ...c, label: label(c.label), group: "page" as const, run }] : []; });

export const navWithKeys = <T extends Destination>(pages: readonly T[], bound: readonly BoundCommand[]): T[] =>
  pages.map((p) => ({ ...p, keys: bound.find((c) => c.id === (p.command ?? goId(p.to)))?.keys ?? [] }));

export function keymap<T extends { id: string; keys?: readonly string[] }>(commands: readonly T[], chosen: Readonly<Record<string, readonly string[]>> = {}): (T & { keys: readonly string[] })[] {
  const theirs = new Set(commands.flatMap((c) => chosen[c.id] ?? []));
  const used = new Set<string>();
  return commands.map((c) => {
    const keys = (Object.hasOwn(chosen, c.id) ? chosen[c.id]! : (c.keys ?? []).filter((k) => !theirs.has(k))).filter((k) => !used.has(k));
    keys.forEach((k) => used.add(k));
    return { ...c, keys };
  });
}

export interface CatalogueEntry { id: string; label: string; icon?: string; group: CommandGroup; page: string; own: readonly string[]; keys: readonly string[]; chosen: boolean }

export function keyCatalogue(global: readonly (Said<CommandSpec> & { group: CommandGroup })[], pages: readonly PageCommands[],
  chosen: Readonly<Record<string, readonly string[]>>, { label }: Tongue): CatalogueEntry[] {
  const own = <T extends { keys?: readonly string[] }>(c: T) => ({ ...c, own: c.keys ?? [] });
  const entry = (c: Said<CommandSpec> & { group: CommandGroup; own: readonly string[]; keys: readonly string[] }, page = ""): CatalogueEntry =>
    ({ id: c.id, label: c.label, icon: c.icon, group: c.group, page, own: c.own, keys: c.keys, chosen: Object.hasOwn(chosen, c.id) });
  const everywhere = global.map(own);
  const listed = new Set<string>();
  return [
    ...keymap(everywhere, chosen).map((c) => entry(c)),
    ...pages.flatMap((p) => keymap([...p.list.map((c) => own({ ...c, label: label(c.label), group: "page" as const })), ...everywhere], chosen)
      .slice(0, p.list.length).map((c) => entry(c, label(p.page))).filter((e) => !listed.has(`${e.page}\0${e.id}`) && !!listed.add(`${e.page}\0${e.id}`))),
  ];
}

/** A command of the catalogue, once: the pages that declare it when several do, and, where its keys do not act the same on each, who takes them. */
export interface CatalogueRow extends CatalogueEntry { pages: string; differs: string }

const keysSaid = (keys: readonly string[]) => keys.map((k) => kbds(k).join(" ")).join(", ");

function catalogueRow(on: readonly CatalogueEntry[], entries: readonly CatalogueEntry[], { t }: Tongue): CatalogueRow {
  const acting = on.reduce((best, e) => (e.keys.length > best.keys.length ? e : best));
  const row = { ...acting, page: on[0]!.page, pages: on.length > 1 ? on.map((e) => t("shell.keys.page", { page: e.page })).join(", ") : "", differs: "" };
  if (on.every((e) => e.keys.join() === acting.keys.join())) return row;
  const lost = (e: CatalogueEntry) => acting.keys.filter((k) => !e.keys.includes(k));
  const taker = (e: CatalogueEntry) => entries.find((x) => x.page === e.page && x.id !== e.id && x.keys.some((k) => lost(e).includes(k)));
  const said = on.filter((e) => e !== acting).filter((e) => lost(e).length).map((e) => {
    const by = taker(e);
    return by ? t("shell.keys.takenBy", { command: by.label, page: e.page }) : t("shell.keys.noneOn", { page: e.page });
  });
  return { ...row, differs: [t("shell.keys.actsOn", { keys: keysSaid(acting.keys), page: acting.page }), ...said].join(", ") };
}

/** The catalogue as it is read: a row a command, under the first page that declares it. */
export function catalogueSections(entries: readonly CatalogueEntry[], tongue: Tongue): { title: string; entries: CatalogueRow[] }[] {
  const { t } = tongue;
  const rows = [...Map.groupBy(entries, (e) => e.id).values()].map((on) => catalogueRow(on, entries, tongue));
  const pages = [...new Set(rows.filter((e) => e.page).map((e) => e.page))];
  return [
    { title: t("shell.palette.groups.go"), entries: rows.filter((e) => e.group === "go") },
    { title: t("shell.palette.groups.console"), entries: rows.filter((e) => e.group === "console") },
    ...pages.map((p) => ({ title: t("shell.keys.page", { page: p }), entries: rows.filter((e) => e.page === p) })),
  ].filter((s) => s.entries.length);
}

export const shortcutKey = (k: string): string => (k.includes(" ") ? k.replace(" ", "-") : k.replaceAll("+", "_"));

/** A chord with ctrl, alt or meta acts even in a field being typed in; a plain key, or two, never. */
export const whileTyping = (k: string): boolean => k.split("+").slice(0, -1).some((m) => m !== "shift");

export interface CommandEvent { type: "command"; id: string; via: "key" | "palette" }

export const announced = <T extends { id: string; run: () => void }>(command: T, via: CommandEvent["via"], say: (event: CommandEvent) => void): T =>
  ({ ...command, run: () => { say({ type: "command", id: command.id, via }); command.run(); } });

export const shortcuts = (bound: readonly BoundCommand[], typingNow: () => boolean = () => false): Record<string, { handler: () => void; usingInput: boolean }> =>
  Object.fromEntries(bound.flatMap((c) => c.keys.map((k) => {
    const chord = whileTyping(k);
    return [shortcutKey(k), { handler: chord ? c.run : () => { if (!typingNow()) c.run(); }, usingInput: chord }];
  })));

export const typing = (el: { tagName?: string; isContentEditable?: boolean } | null | undefined): boolean =>
  !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || !!el.isContentEditable);

/* The command a symbol key reaches under ⌥ (macOS) or AltGr (`ctrl+alt` with `AltGraph`), which `defineShortcuts` refuses (it drops any key made with ⌥; ADR 0031 D3): a key of one character, neither letter nor digit, declared with no modifier (`{`, `]`, `?`). Only the case with ⌥ is read here: the case without it stays `defineShortcuts`', so nothing fires twice. */
export const symbolUnderAlt = (bound: readonly BoundCommand[], e: { key: string; altKey: boolean; ctrlKey: boolean; metaKey: boolean; altGraph: boolean }): BoundCommand | undefined => {
  if (!e.altKey || e.metaKey || (e.ctrlKey && !e.altGraph) || e.key.length !== 1) return undefined;
  return bound.find((c) => c.keys.some((k) => k === e.key && !/[\p{L}\p{N}+ ]/u.test(k)));
};

export const kbds = (k: string | undefined): string[] => (k ? k.split(/[+ ]/).map((key) => (key.length === 1 ? key.toUpperCase() : key)) : []);

export const commandKbds = (bound: readonly BoundCommand[], id: string): string[] => kbds(bound.find((c) => c.id === id)?.keys[0]);

export const PALETTE_GROUPS: Record<CommandGroup, MessageKey> = { page: tk("shell.palette.groups.page"), go: tk("shell.palette.groups.go"), console: tk("shell.palette.groups.console") };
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
