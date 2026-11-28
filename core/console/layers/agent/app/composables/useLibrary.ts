// The Library's views as a page draws them (ADR 0077, ADR 0088; card 214): the lists are the layout's (the layout reads them, once on each arrival on a view of
// the Library) and taken here under their names, so a page reads nothing when it is shown; each act that went through tells `onChange`, which reads them again.
// The sources' usage (« Utilisés »: it reads the sessions' streams) is read on demand, `readUsage`, by the view that shows it, and again after each act once it has been.
// A refusal of the brick stays in `failure`.
import { LIBRARY_KEYS, type AgentPreview, type AvatarView, type TemplateView } from "../utils/library";
import type { AgentListing, PersonaView } from "../utils/assignments";
import type { LibrarySkill, SkillDetail, SkillSource } from "../utils/agentSkills";

export function useLibrary(onChange: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const catalogue = useNuxtData<LibrarySkill[]>(LIBRARY_KEYS.catalogue).data;
  const sources = useNuxtData<SkillSource[]>(LIBRARY_KEYS.sources).data;
  const agents = useNuxtData<AgentListing>(LIBRARY_KEYS.agents).data;   // the names of the agents the skills are installed on
  const avatars = useNuxtData<AvatarView[]>(LIBRARY_KEYS.avatars).data;
  const personas = useNuxtData<PersonaView[]>(LIBRARY_KEYS.personas).data;
  const templates = useNuxtData<TemplateView[]>(LIBRARY_KEYS.templates).data;

  const usage = useAsyncData<SkillSource[]>("skills-usage", () => api.sourcesUsage(), { server: false, lazy: true, immediate: false });
  let asked = false;
  const reading = computed(() => usage.status.value === "pending");
  const readUsage = async () => { asked = true; await usage.refresh(); };

  const again = () => Promise.all([onChange(), ...(asked ? [usage.refresh()] : [])]);
  /** Returns true when the act went through. */
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await again();
    return true;
  }
  const pulledAgent = ref("");
  /** Writes a skill of the instance; returns it, or null when the brick refused (its why in `failure`). */
  async function write(name: string, description: string): Promise<SkillDetail | null> {
    let made: SkillDetail | null = null;
    await act(async () => { made = await api.writeSkill(name, description); });
    return made;
  }

  /** What pulling the agent would write and grant, read and written nowhere; null when the brick refused (its why in `failure`). */
  async function preview(word: string, source: string): Promise<AgentPreview | null> {
    let shown: AgentPreview | null = null;
    pulledAgent.value = "";
    await run(async () => { shown = await api.previewTemplate(word, source); });
    return shown;
  }

  return {
    catalogue, sources, agents, usage: usage.data, reading, readUsage, avatars, personas, templates, preview,
    /** The agent the last pull made, by its id (the screen offers to cast a persona on it; nothing is cast): empty until a pull went through. */
    pulledAgent,
    pullAgent: (word: string, source: string, version: string, pins: Record<string, string> = {}) =>
      act(async () => { pulledAgent.value = (await api.pullTemplate(word, source, version, pins)).agent; }), busy, failure, write,
    plug: (source: string) => act(() => api.plug(source)),
    unplug: (source: string) => act(() => api.unplug(source)),
    check: () => act(() => api.refreshSources()),
    install: (agent: string, name: string) => act(() => api.edit(agent, { install: [name] })),
    uninstall: (agent: string, name: string) => act(() => api.edit(agent, { uninstall: [name] })),
    pull: (names: string[]) => act(() => api.pull(names)),
    pullAvatars: (names: string[]) => act(() => api.pullAvatars(names)),
    /** A persona is pulled with its avatar, at one version; nothing of the cast is written. */
    pullPersonas: (words: string[]) => act(() => api.pullPersonas(words)),
    replacePersona: (word: string) => act(() => api.choosePersona(word, "replace")),
    keepPersona: (word: string) => act(() => api.choosePersona(word, "keep")),
    pullCollection: (collection: string) => act(() => api.pullAvatars([], collection)),
    upgrade: (names: string[]) => act(() => api.upgrade(names)),
    replace: (name: string) => act(() => api.chooseAvatar(name, "replace")),
    keep: (name: string) => act(() => api.chooseAvatar(name, "keep")),
  };
}
