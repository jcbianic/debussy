// read once on each arrival on a view of the Library (`onLibrary`, useLibraryRead)
import { connectorsSaid, connectorsTally } from "../utils/agentConnectors";
import type { Tally } from "../../../../app/utils/libraryFilter";

export function useAgentLibrary(onLibrary: () => boolean, term: () => string = () => "") {
  const read = agentLibraryReads();
  const catalogue = useLibraryRead(read.catalogue(), onLibrary);
  const sources = useLibraryRead(read.sources(), onLibrary);
  const avatars = useLibraryRead(read.avatars(), onLibrary);
  const personas = useLibraryRead(read.personas(), onLibrary);
  const templates = useLibraryRead(read.templates(), onLibrary);
  const agents = useLibraryRead(read.agents(), onLibrary);
  const connectors = useLibraryRead(read.connectors(), onLibrary);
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
