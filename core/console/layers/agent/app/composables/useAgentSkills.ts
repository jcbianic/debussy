// An agent's skills (ADR 0066), from its page: what is installed with its use, the catalogue of the instance's libraries, the libraries
// themselves, and a skill explored before it is installed. Read on demand, only while its tab is shown (the use reads every session's
// stream), and again after each act; an answer that says the same leaves the data as it is. A refusal of the brick stays in `failure`.
import type { Installed, LibrarySkill, SkillDetail, SkillSource, SkillUsage } from "../utils/agentSkills";

export function useAgentSkills(id: Ref<string>, shown: Ref<boolean>, done: () => Promise<unknown> = async () => {}) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();

  function read<T>(name: string, fn: () => Promise<T>) {
    const held: { data?: Ref<T | null | undefined> } = {};
    const reading = useAsyncData(
      () => `agent-skills-${name}-${id.value}`,
      async () => (shown.value ? keepSame(held.data?.value, await fn()) : (held.data?.value ?? null)),
      { watch: [shown], lazy: true, server: false },
    );
    held.data = reading.data as Ref<T | null | undefined>;
    return reading;
  }
  const usage = read<SkillUsage[]>("usage", () => api.skillUsage(id.value));
  const catalogue = read<LibrarySkill[]>("catalogue", () => api.catalogue(id.value));
  const sources = read<SkillSource[]>("sources", () => api.sources());
  const open = ref("");
  const detail = ref<SkillDetail | null>(null);

  const again = () => Promise.all([usage.refresh(), catalogue.refresh(), sources.refresh(), done()]);
  /** Returns true when the act went through. */
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await again();
    return true;
  }

  /** Reads a skill's SKILL.md and files, or closes the reading (an empty name). */
  async function explore(name: string): Promise<boolean> {
    open.value = name;
    detail.value = null;
    if (!name) return true;
    return run(async () => { detail.value = await api.skill(name); });
  }

  return {
    usage: usage.data, catalogue: catalogue.data, sources: sources.data, open, detail, busy, failure, explore,
    install: (names: string[]) => act((): Promise<Installed> => api.install(id.value, names)),
    uninstall: (names: string[]) => act((): Promise<Installed> => api.uninstall(id.value, names)),
    plug: (source: string) => act(() => api.plug(source)),
    unplug: (source: string) => act(() => api.unplug(source)),
    update: () => act(() => api.refreshSources()),
  };
}
