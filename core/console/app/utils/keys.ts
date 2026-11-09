// The console's keyboard (ADR 0024), without Vue or Nuxt: its commands, the keys bound to each (its own, or those the instance chooses in
// its debussy.toml, `[shortcuts]`, read and normalized by the domain), and what Nuxt UI's defineShortcuts and UKbd read. One keymap for
// the whole console: the layout resolves it and binds it once (useKeymap); the palette lists it. Tested by `pnpm test`.
//
// A shortcut, as the domain normalizes it: a key and its modifiers (`meta+k`, `?`, `ctrl+alt+b`; meta is ⌘ on macOS, Ctrl elsewhere)
// or two plain keys one after the other (`g s`).

/** Where a command is shown in the palette: a view or a step of the page shown, going to a page, a gesture of the console. */
export type CommandGroup = "page" | "go" | "console";

/** Something the console does on request. `id`: stable, how the instance names it to choose its keys (`go.sessions`); `keys`: those
 * bound to it unless the instance chooses others. */
export interface Command { id: string; label: string; group: CommandGroup; icon?: string; keys?: readonly string[]; run: () => void }

/** A command and the keys it answers to now. */
export interface BoundCommand extends Command { keys: readonly string[] }

/** A page the console goes to: an entry of the sidebar, a tab, a page apart; `keys`: the shortcut that goes there by default. */
export interface Destination { to: string; label: string; icon?: string; keys?: readonly string[] }

/** The command that goes to a page: its id is its address, dotted (`/observability/host`: `go.observability.host`). */
export const goId = (to: string): string => ["go", ...to.split("/").filter(Boolean)].join(".");

export const goCommand = (d: Destination, go: (to: string) => void): Command =>
  ({ id: goId(d.to), label: d.label, group: "go", icon: d.icon, keys: d.keys, run: () => go(d.to) });

/** The console's own gestures: the layout gives each its act, or none when it has nothing to do on this page. */
export const CONSOLE_COMMANDS = {
  palette: { label: "Palette des commandes et des raccourcis", icon: "i-lucide-command", keys: ["meta+k", "?"] },
  search: { label: "Chercher dans la page", icon: "i-lucide-search", keys: ["/"] },
  up: { label: "Remonter d'un niveau", icon: "i-lucide-corner-left-up", keys: ["u"] },
  sidebar: { label: "Barre latérale : replier, déplier", icon: "i-lucide-panel-left", keys: ["meta+b"] },
  rail: { label: "Panneau de la page : replier, déplier", icon: "i-lucide-panel-right", keys: ["meta+shift+b"] },
} as const satisfies Record<string, Omit<Command, "id" | "group" | "run">>;
export type ConsoleCommand = keyof typeof CONSOLE_COMMANDS;

/** The console's commands that have an act now, in their order. `up` goes to a page: it is among them. */
export const consoleCommands = (acts: Partial<Record<ConsoleCommand, () => void>>): Command[] =>
  (Object.keys(CONSOLE_COMMANDS) as ConsoleCommand[]).flatMap((id) => {
    const run = acts[id];
    return run ? [{ id, ...CONSOLE_COMMANDS[id], group: id === "up" ? "go" as const : "console" as const, run }] : [];
  });

/** Pages to go to (the sidebar's entries) with the keys that go there now, once the keymap resolved: what their tooltips show. */
export const navWithKeys = <T extends Destination>(pages: readonly T[], bound: readonly BoundCommand[]): T[] =>
  pages.map((p) => ({ ...p, keys: bound.find((c) => c.id === goId(p.to))?.keys ?? [] }));

/** The keymap: each command with its keys, the instance's when it chooses them (it may choose none), else its own, less those the
 * instance gives another command; a key two commands claim of their own goes to the first (the page's commands come first). */
export function keymap(commands: readonly Command[], chosen: Readonly<Record<string, readonly string[]>> = {}): BoundCommand[] {
  const theirs = new Set(commands.flatMap((c) => chosen[c.id] ?? []));
  const used = new Set<string>();
  return commands.map((c) => {
    const keys = (Object.hasOwn(chosen, c.id) ? chosen[c.id]! : (c.keys ?? []).filter((k) => !theirs.has(k))).filter((k) => !used.has(k));
    keys.forEach((k) => used.add(k));
    return { ...c, keys };
  });
}

/** The key Nuxt UI's defineShortcuts reads for a shortcut: `meta_k`, `g-s`. */
export const shortcutKey = (k: string): string => (k.includes(" ") ? k.replace(" ", "-") : k.replaceAll("+", "_"));

/** A chord with ctrl, alt or meta acts even in a field being typed in; a plain key, or two, never. */
export const whileTyping = (k: string): boolean => k.split("+").slice(0, -1).some((m) => m !== "shift");

/** What defineShortcuts binds: every key of every command. */
export const shortcuts = (bound: readonly BoundCommand[]): Record<string, { handler: () => void; usingInput: boolean }> =>
  Object.fromEntries(bound.flatMap((c) => c.keys.map((k) => [shortcutKey(k), { handler: c.run, usingInput: whileTyping(k) }])));

/** A shortcut's keys, as UKbd draws them one by one, a letter as on its keycap (`meta+k`: meta, K; `g s`: G, S); none for no shortcut. */
export const kbds = (k: string | undefined): string[] => (k ? k.split(/[+ ]/).map((key) => (key.length === 1 ? key.toUpperCase() : key)) : []);

/** The first shortcut of a command, as UKbd draws it: what a tooltip shows. */
export const commandKbds = (bound: readonly BoundCommand[], id: string): string[] => kbds(bound.find((c) => c.id === id)?.keys[0]);

/** The palette's groups, in this order, without the empty ones; each command with its first shortcut. */
export const PALETTE_GROUPS: Record<CommandGroup, string> = { page: "Cette page", go: "Aller à", console: "Console" };
export interface PaletteItem { id: string; label: string; icon?: string; kbds: string[] }
export const paletteGroups = (bound: readonly BoundCommand[]): { id: CommandGroup; label: string; items: PaletteItem[] }[] =>
  (Object.keys(PALETTE_GROUPS) as CommandGroup[])
    .map((g) => ({ id: g, label: PALETTE_GROUPS[g], items: bound.filter((c) => c.group === g).map((c) => ({ id: c.id, label: c.label, icon: c.icon, kbds: kbds(c.keys[0]) })) }))
    .filter((g) => g.items.length);
