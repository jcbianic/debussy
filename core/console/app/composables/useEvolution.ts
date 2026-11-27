// The request for an evolution (ADR 0101), as the shell offers it to every layer: whether the instance has a board of its own to receive one
// (`is_self`, read once: absent until read, and when it cannot be), the request itself (a card of that board, its handler started: the card and
// the session come back), and the open requests that came from a place. The shell names no brick: each layer mounts the gesture through it
// (AskEvolution) with its own place, `board:<id>`, `agent:<id>`, `card:<n>` or `instance`.
export function useEvolution() {
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const own = ref<string | null>(null);   // the name of the instance's own board; null: none, or not read
  if (!import.meta.server) {
    gateway<{ boards: { is_self: boolean; name: string }[] }>("/api/boards").then((l) => { const self = l.boards.find((b) => b.is_self); own.value = self ? self.name ?? "" : null; }, () => { own.value = null; });
  }
  return {
    /** Whether the gesture is offered: the instance has a board of its own. */
    available: computed(() => own.value !== null),
    /** The name of that board, what a request says it goes to. */
    target: computed(() => own.value ?? ""),
    /** A request asked from `from`: the card born, and the session of its handler (empty while the board's capacity holds it back). */
    async ask(text: string, files: File[], from: string): Promise<Schemas["Requested"]> {
      return gateway<Schemas["Requested"]>("/api/cards/requests", { method: "POST", body: { text, files: await Promise.all(files.map(toUpload)), asked_from: from } });
    },
    /** A message to the handler of a request, by its card (the card's own door: a card put aside keeps it, and the current handler gets it). */
    async tell(card: number, text: string, files: File[]): Promise<Schemas["Told"]> {
      return gateway<Schemas["Told"]>(`/api/cards/${card}/handler`, { method: "POST", body: { text, files: await Promise.all(files.map(toUpload)) } });
    },
    /** The requests asked from `from` that are still open (neither archived nor at an end state of their board). */
    open(from: string): Promise<Schemas["CardListing"]> {
      return gateway<Schemas["CardListing"]>("/api/cards", { query: { asked_from: from, open: true } });
    },
  };
}
