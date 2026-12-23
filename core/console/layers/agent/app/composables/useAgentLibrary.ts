// read once on each arrival on a view of the Library (`onLibrary`, useLibraryRead)
import type { AgentListing, PersonaView } from "../utils/assignments";
import { connectorsSaid, connectorsTally, type ConnectorCatalogue } from "../utils/agentConnectors";
import type { LibrarySkill, SkillSource } from "../utils/agentSkills";
import { LIBRARY_KEYS, type AvatarView, type TemplateView } from "../utils/library";
import type { Tally } from "../../../../app/utils/libraryFilter";

export function useAgentLibrary(onLibrary: () => boolean, term: () => string = () => "") {
  const api = useAssignmentsApi();
  const catalogue = useLibraryRead<LibrarySkill[]>(LIBRARY_KEYS.catalogue, () => api.catalogue(""), onLibrary);
  const sources = useLibraryRead<SkillSource[]>(LIBRARY_KEYS.sources, () => api.sources(), onLibrary);
  const avatars = useLibraryRead<AvatarView[]>(LIBRARY_KEYS.avatars, () => api.avatars(), onLibrary);
  const personas = useLibraryRead<PersonaView[]>(LIBRARY_KEYS.personas, () => api.offeredPersonas(), onLibrary);
  const templates = useLibraryRead<TemplateView[]>(LIBRARY_KEYS.templates, () => api.templates(), onLibrary);
  const agents = useLibraryRead<AgentListing>(LIBRARY_KEYS.agents, () => api.agents(), onLibrary);
  const connectors = useLibraryRead<ConnectorCatalogue>(LIBRARY_KEYS.connectors, () => api.connectors(), onLibrary);
  const reads = [catalogue, sources, connectors, avatars, personas, templates, agents];

  const of = <T>(list: { data: Ref<T | undefined> }, count: (data: T) => Tally) => computed<Tally | null>(() => (list.data.value ? count(list.data.value) : null));
  const tallies: Record<string, ComputedRef<Tally | null>> = {
    [tk("agent.libraryPage.viewSkills")]: of(catalogue, (d) => skillsTally(d, term())),
    [tk("agent.libraryPage.viewConnectors")]: of(connectors, (d) => connectorsTally(d, term())),
    [tk("agent.libraryPage.viewAvatars")]: of(avatars, (d) => avatarsTally(d, term())),
    [tk("agent.libraryPage.viewAgents")]: of(templates, (d) => templatesTally(d, term())),
    [tk("agent.libraryPage.viewPersonas")]: of(personas, (d) => personasTally(d, term())),
    [tk("agent.libraryPage.viewSources")]: of(sources, (d) => sourcesTally(d, term())),
    [tk("agent.libraryPage.viewUpdates")]: computed(() => (catalogue.data.value && avatars.data.value && personas.data.value
      ? updatesTally(skillUpdates(catalogue.data.value), avatarUpdates(avatars.data.value), personaUpdates(personas.data.value), term()) : null)),
  };
  const tongue = useTongue();
  /** What a tab says in place of its number, when the number alone would mix two things. */
  const said = { [tk("agent.libraryPage.viewConnectors")]: computed(() => (connectors.data.value ? connectorsSaid(connectors.data.value, tongue.value, term()) : null)) };
  const refresh = () => Promise.all(reads.map((r) => r.refresh())).then(() => undefined);
  return { tallies, said, sources: sources.data, refresh };
}
