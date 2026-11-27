// An agent's skills (ADR 0066), from its page: what is installed with its use, the instance's catalogue, and a skill explored before it
// is installed (the sources are the page Library's: useLibrary). Read on demand, only while its tab is shown (the use reads every session's
// stream), and again after each act; an answer that says the same leaves the data as it is. A refusal of the brick stays in `failure`.
import type { Installed, LibrarySkill, SkillDetail, SkillUsage } from "../utils/agentSkills";

export function useAgentSkills(id: Ref<string>, shown: Ref<boolean>, done: () => Promise<unknown> = async () => {}) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const tongue = useTongue();
  const readFailure = ref("");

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
  const open = ref("");
  const detail = ref<SkillDetail | null>(null);

  const again = () => Promise.all([usage.refresh(), catalogue.refresh(), done()]);
  /** Returns true when the act went through. */
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await again();
    return true;
  }

  /** Reads a skill's SKILL.md and files, or closes the reading (an empty name). Its refusal is `readFailure`, apart from the acts' `failure`;
   *  an answer that comes after another skill was asked for is dropped. */
  async function explore(name: string): Promise<boolean> {
    open.value = name;
    detail.value = null;
    readFailure.value = "";
    failure.value = "";
    if (!name) return true;
    try {
      const read = await api.skill(name);
      if (open.value === name) detail.value = read;
      return true;
    } catch (e) {
      if (open.value === name) readFailure.value = errorText(e, tongue.value);
      return false;
    }
  }

  return {
    usage: usage.data, catalogue: catalogue.data, open, detail, busy, failure, readFailure, explore,
    install: (names: string[]) => act((): Promise<Installed> => api.install(id.value, names)),
    unlock: (name: string) => act(() => api.unlockSkill(name)),
    uninstall: (names: string[]) => act((): Promise<Installed> => api.uninstall(id.value, names)),
  };
}
