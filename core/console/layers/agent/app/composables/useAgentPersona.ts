// each act reads the personas again, then the page (`done`), so that every surface shows it at once
import type { PersonaView } from "../utils/assignments";

export function useAgentPersona(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const personas = ref<PersonaView[]>([]);
  const faces = ref<string[]>([]);

  async function load(): Promise<void> {
    personas.value = await api.personas();
    faces.value = (await api.avatars()).filter((a) => a.state === "pulled").map((a) => `avatars/${a.name}`);
  }
  async function act(fn: () => Promise<unknown>): Promise<boolean> {
    if (!(await run(fn))) return false;
    await load();
    await done();
    return true;
  }

  return {
    busy, failure, personas, faces, load,
    cast: (word: string) => act(() => api.edit(id.value, { persona: word })),
    write: (word: string, name: string, face: string, personality: string) =>
      act(() => (word ? api.writePersona(word, { name: name.trim(), face, personality: personality.trim() }) : api.createPersona({ name: name.trim(), face, personality: personality.trim() }))),
    rename: (word: string, to: string) => act(() => api.renamePersona(word, to.trim())),
    drop: (word: string) => act(() => api.dropPersona(word)),
  };
}
