// What the console tells an extension's console layer (ADR 0083, which amends ADR 0057 D11): a closed list of events, said by the
// keymap (`command`) and by the composer (`compose`), heard by the plugin of a layer (`onConsoleEvent`). The events carry words of the
// code (a command's id, a surface), never a text the Director wrote. Without a listener, nothing happens: the core observes nothing itself.

/** What the console says. A command's `via` is the key that ran it or the palette; a composer says only what it knows exactly: it
 * emitted `submit` (`sent`), or the Director asked for a rewording (`reword-asked`) or took the proposal (`reword-accepted`). */
export type ConsoleEvent =
  | CommandEvent
  | { type: "compose"; surface: ComposerSurface; outcome: "sent" | "reword-asked" | "reword-accepted"; files: number };

type Listener = (event: ConsoleEvent) => void;
const listeners: Listener[] = [];

/** For an extension's plugin: hear every event, for as long as the console lives (in the browser only: the server hears nothing, and
 * a listener kept there would outlive its request). Gives back what stops it. */
export function onConsoleEvent(listener: Listener): () => void {
  if (typeof window === "undefined") return () => {};
  listeners.push(listener);
  return () => { const i = listeners.indexOf(listener); if (i >= 0) listeners.splice(i, 1); };
}

/** For the keymap and the composer: tell every listener. One at fault stops neither the others nor the command or the send. */
export function emitConsoleEvent(event: ConsoleEvent) {
  for (const listener of [...listeners]) {
    try { listener(event); } catch { /* an extension's fault is its own: the command runs, the message goes */ }
  }
}
