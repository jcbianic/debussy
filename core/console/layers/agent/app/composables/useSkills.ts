// The page Skills (ADR 0077): the instance's catalogue and its libraries, read when the page is shown (the brick reads git: never polled)
// and again after each act. Their usage (« Utilisés », it reads the sessions' streams) is read on demand, `readUsage`, by the tab that shows
// it, and again after each act once it has been. A refusal of the brick stays in `failure`.
import type { LibrarySkill, SkillDetail, SkillSource } from "../utils/agentSkills";

export function useSkills() {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const catalogue = useAsyncData<LibrarySkill[]>("skills-catalogue", () => api.catalogue(""), { server: false, lazy: true });
  const sources = useAsyncData<SkillSource[]>("skills-sources", () => api.sources(), { server: false, lazy: true });
  const usage = useAsyncData<SkillSource[]>("skills-usage", () => api.sourcesUsage(), { server: false, lazy: true, immediate: false });
  let asked = false;
  const reading = computed(() => usage.status.value === "pending");
  const readUsage = async () => { asked = true; await usage.refresh(); };

  const again = () => Promise.all([catalogue.refresh(), sources.refresh(), ...(asked ? [usage.refresh()] : [])]);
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
    catalogue: catalogue.data, sources: sources.data, usage: usage.data, reading, readUsage, busy, failure, write,
    plug: (source: string) => act(() => api.plug(source)),
    unplug: (source: string) => act(() => api.unplug(source)),
    check: () => act(() => api.refreshSources()),
    pull: (names: string[]) => act(() => api.pull(names)),
    upgrade: (names: string[]) => act(() => api.upgrade(names)),
  };
}
