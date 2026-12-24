// read when the page is shown (`mcp.toml` and `.env.local` are files), never polled
export function useAgentConnector(name: MaybeRefOrGetter<string>) {
  const read = agentLibraryReads();
  const page = useRead(...readOf(() => read.connector(toValue(name))));
  const agents = useRead(...readOf(read.agents()), { lazy: true });
  useRead(...readOf(read.connectors()), { lazy: true });   // read again for the menu that adds it to an agent (useAgentConnectorAdd)
  const missing = computed(() => !page.data.value && isNotFound(page.error.value));
  const failure = computed(() => (page.error.value && !page.data.value && !missing.value ? errorText(page.error.value, useTongue().value) : ""));
  return { page: page.data, agents: agents.data, missing, failure };
}
