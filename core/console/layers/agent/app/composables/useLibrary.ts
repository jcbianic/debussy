// the lists are the layout's and taken here under their names, so a page reads nothing when it is shown
import { LIBRARY_KEYS, avatarUpdates, personaUpdates, updatesTally, type AgentPreview, type AvatarView, type TemplateView } from "../utils/library";
import type { AgentListing, PersonaView } from "../utils/assignments";
import { skillUpdates, type LibrarySkill, type SkillDetail, type SkillSource } from "../utils/agentSkills";

export interface Reread {
  phase?: "reading" | "current" | "failed";   // current: ~3 s, then cleared
  from?: string;                              // the version seen before it first moved here; kept until the page is left
  why?: string;                               // failed: the brick's reason, for the row; never the page's `failure`
}
export type Said = { source: string; outcome: "current" | "moved" | "failed"; why?: string };
const CURRENT_FOR = 3000;

export function useLibrary(onChange: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const catalogue = useNuxtData<LibrarySkill[]>(LIBRARY_KEYS.catalogue).data;
  const sources = useNuxtData<SkillSource[]>(LIBRARY_KEYS.sources).data;
  const agents = useNuxtData<AgentListing>(LIBRARY_KEYS.agents).data;
  const avatars = useNuxtData<AvatarView[]>(LIBRARY_KEYS.avatars).data;
  const personas = useNuxtData<PersonaView[]>(LIBRARY_KEYS.personas).data;
  const templates = useNuxtData<TemplateView[]>(LIBRARY_KEYS.templates).data;

  const usage = useRead<SkillSource[]>("skills-usage", () => api.sourcesUsage(), { server: false, lazy: true, immediate: false });
  let asked = false;
  const reading = computed(() => usage.status.value === "pending" || (usage.status.value === "idle" && !usage.data.value));   // asked, or about to be
  const readUsage = async () => { asked = true; if (usage.status.value !== "pending") await usage.refresh(); };

  const again = () => Promise.all([onChange(), ...(asked ? [usage.refresh()] : [])]);
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await again();
    return true;
  }
  const tongue = useTongue();
  const rereads = ref<Record<string, Reread>>({});
  const said = ref<Said[]>([]);
  const timers = new Set<ReturnType<typeof setTimeout>>();
  onScopeDispose(() => { timers.forEach(clearTimeout); timers.clear(); });
  const updates = computed(() => updatesTally(skillUpdates(catalogue.value ?? []), avatarUpdates(avatars.value ?? []), personaUpdates(personas.value ?? [])));
  const versionOf = (source: string) => (sources.value ?? []).find((s) => s.source === source)?.commit || "";
  /** Tells what each source gave, once the lists are read again: an empty line first, so a text said twice is announced twice. */
  async function announce(list: Said[]) {
    said.value = [];
    await nextTick();
    said.value = list;
  }
  function settleReread(source: string, before: string): Said {
    const row = rereads.value[source] ?? {};
    if (versionOf(source) !== before) {
      rereads.value = { ...rereads.value, [source]: { from: row.from ?? before } };
      return { source, outcome: "moved" };
    }
    rereads.value = { ...rereads.value, [source]: { ...row, phase: "current" } };
    const timer = setTimeout(() => {
      timers.delete(timer);
      if (rereads.value[source]?.phase === "current") rereads.value = { ...rereads.value, [source]: { ...rereads.value[source], phase: undefined } };
    }, CURRENT_FOR);
    timers.add(timer);
    return { source, outcome: "current" };
  }
  async function refreshSources(source: string) {
    if (busy.value || rereads.value[source]?.phase === "reading") return;
    const before = versionOf(source);
    rereads.value = { ...rereads.value, [source]: { from: rereads.value[source]?.from, phase: "reading" } };
    try {
      await api.refreshSources(source);
    } catch (e) {
      const why = errorText(e, tongue.value);
      rereads.value = { ...rereads.value, [source]: { from: rereads.value[source]?.from, phase: "failed", why } };
      await announce([{ source, outcome: "failed", why }]);
      return;
    }
    await again();
    await announce([settleReread(source, before)]);
  }
  async function check(): Promise<boolean> {
    const before = Object.fromEntries((sources.value ?? []).filter((s) => s.commit).map((s) => [s.source, s.commit]));
    if (!(await act(() => api.refreshSources()))) return false;
    await announce(Object.keys(before).filter((s) => versionOf(s)).map((s) => settleReread(s, before[s]!)));
    return true;
  }
  const pulledAgent = ref("");
  async function write(name: string, description: string): Promise<SkillDetail | null> {
    let made: SkillDetail | null = null;
    await act(async () => { made = await api.writeSkill(name, description); });
    return made;
  }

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
    check, refreshSources, rereads, said, updates,
    install: (agent: string, name: string) => act(() => api.edit(agent, { install: [name] })),
    uninstall: (agent: string, name: string) => act(() => api.edit(agent, { uninstall: [name] })),
    pull: (names: string[]) => act(() => api.pull(names)),
    pullAvatars: (names: string[]) => act(() => api.pullAvatars(names)),
    pullPersonas: (words: string[]) => act(() => api.pullPersonas(words)),
    replacePersona: (word: string) => act(() => api.choosePersona(word, "replace")),
    keepPersona: (word: string) => act(() => api.choosePersona(word, "keep")),
    pullCollection: (collection: string) => act(() => api.pullAvatars([], collection)),
    upgrade: (names: string[]) => act(() => api.upgrade(names)),
    replace: (name: string) => act(() => api.chooseAvatar(name, "replace")),
    keep: (name: string) => act(() => api.chooseAvatar(name, "keep")),
  };
}
