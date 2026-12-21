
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

export function emitConsoleEvent(event: ConsoleEvent) {
  for (const listener of [...listeners]) {
    try { listener(event); } catch { /* an extension's fault is its own: the command runs, the message goes */ }
  }
}
