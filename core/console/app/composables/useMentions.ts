export function useMentions(): MentionSource {
  const tongue = useTongue();
  const gateway = useGateway();
  let agents: Promise<{ id: string; name: string; title?: string }[]> | null = null;
  const readAgents = () => (agents ??= gateway<{ agents: { id: string; name: string; title?: string }[] }>("/api/agents").then((l) => l.agents).catch(() => { agents = null; return []; }));
  return async (trigger, query) => {
    if (trigger === "@") return agentMentions(await readAgents(), query, tongue.value);
    const found = await gateway<{ cards: { id: number; title: string }[] }>("/api/cards/search", { query: { q: query, limit: 8 } }).catch(() => null);
    return cardMentions(found?.cards ?? []);
  };
}
