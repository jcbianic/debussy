// The lists of the Library this brick offers, and one skill or one connector of them, each written once: the layout holds the lists (useAgentLibrary), and a page's meta
// names those it draws (`reads`), which the server waits for (useLibraryRead). Files are read, in the copies of the sources: `outside`.
import { LIBRARY_KEYS } from "../utils/library";

export const agentLibraryReads = (api = useAssignmentsApi()) => ({
  catalogue: () => ({ key: LIBRARY_KEYS.catalogue, fetch: () => soon(api.catalogue("")), outside: true }),
  sources: () => ({ key: LIBRARY_KEYS.sources, fetch: () => soon(api.sources()), outside: true }),
  avatars: () => ({ key: LIBRARY_KEYS.avatars, fetch: () => soon(api.avatars()), outside: true }),
  personas: () => ({ key: LIBRARY_KEYS.personas, fetch: () => soon(api.offeredPersonas()), outside: true }),
  templates: () => ({ key: LIBRARY_KEYS.templates, fetch: () => soon(api.templates()), outside: true }),
  agents: () => ({ key: LIBRARY_KEYS.agents, fetch: () => soon(api.agents()), outside: true }),
  connectors: () => ({ key: LIBRARY_KEYS.connectors, fetch: () => soon(api.connectors()), outside: true }),
});
