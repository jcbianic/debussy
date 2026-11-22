// The page Skills (ADR 0077): the instance's catalogue and its libraries, read when the page is shown (the brick reads git: never polled)
// and again after each act. A refusal of the brick stays in `failure`.
import type { AgentListing } from "../utils/assignments";
import type { LibrarySkill, SkillDetail, SkillSource } from "../utils/agentSkills";

export function useSkills() {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const catalogue = useAsyncData<LibrarySkill[]>("skills-catalogue", () => api.catalogue(""), { server: false, lazy: true });
  const sources = useAsyncData<SkillSource[]>("skills-sources", () => api.sources(), { server: false, lazy: true });
  // The names of the agents the skills are installed on: read once, apart (a list that fails to read leaves their ids, not an empty page).
  const agents = useAsyncData<AgentListing>("skills-agents", () => api.agents(), { server: false, lazy: true });

  const again = () => Promise.all([catalogue.refresh(), sources.refresh()]);
  /** Returns true when the act went through. */
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await again();
    return true;
  }
  /** Writes a skill of the instance; returns it, or null when the brick refused (its why in `failure`). */
  async function write(name: string, description: string): Promise<SkillDetail | null> {
    let made: SkillDetail | null = null;
    await act(async () => { made = await api.writeSkill(name, description); });
    return made;
  }

  return {
    catalogue: catalogue.data, sources: sources.data, agents: agents.data, busy, failure, write,
    plug: (source: string) => act(() => api.plug(source)),
    unplug: (source: string) => act(() => api.unplug(source)),
    check: () => act(() => api.refreshSources()),
    pull: (names: string[]) => act(() => api.pull(names)),
    upgrade: (names: string[]) => act(() => api.upgrade(names)),
  };
}
