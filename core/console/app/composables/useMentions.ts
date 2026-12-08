// The suggestions of the shell's composers: the agents (read once, on the first `@`, then filtered here) and the cards (asked of the
// gateway's search by what was typed, a few at a time: the ledger alone, no journal read). A failed read suggests nothing and never breaks the composer. The layout provides it.
export function useMentions(): MentionSource {
  const tongue = useTongue();
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  let agents: Promise<{ id: string; name: string; title?: string }[]> | null = null;
  const readAgents = () => (agents ??= gateway<{ agents: { id: string; name: string; title?: string }[] }>("/api/agents").then((l) => l.agents).catch(() => { agents = null; return []; }));
  return async (trigger, query) => {
    if (trigger === "@") return agentMentions(await readAgents(), query, tongue.value);
    const found = await gateway<{ cards: { id: number; title: string }[] }>("/api/cards/search", { query: { q: query, limit: 8 } }).catch(() => null);
    return cardMentions(found?.cards ?? []);
  };
}
