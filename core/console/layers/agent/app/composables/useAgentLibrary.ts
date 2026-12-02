// What the layout reads for the Library's views that this layer brings (ADR 0077, ADR 0088): the catalogue of skills, the sources, the avatars, the
// personas and the agent templates the sources offer, and the agents the skills are installed on, once on each arrival on a view of the Library
// (`onLibrary`, useLibraryRead), never when the route moves from a view to another. The pages take the same data by its key (`useLibrary`).
// Returns the tally of each view of this layer, by the message key of its label (the tab wears its total), of what answers the `term` typed (the lists are
// not read again for it: a tally is a computation), `sources` (for the filter) and `refresh`, which reads them all again (`changed`, after an act).
import type { AgentListing, PersonaView } from "../utils/assignments";
import { connectorsTally, type ConnectorCatalogue } from "../utils/agentConnectors";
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
  // The names of the agents the skills are installed on: apart (a list that fails to read leaves their ids, not an empty page).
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
  const refresh = () => Promise.all(reads.map((r) => r.refresh())).then(() => undefined);
  return { tallies, sources: sources.data, refresh };
}
