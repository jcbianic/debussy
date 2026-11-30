// The Director's persona acts from an agent's page (ADR 0096): the personas of the instance, one cast on the agent (its edit: one line of `cast.toml`), one
// written, renamed or removed. Each act reads the personas again, then the page (`done`), so that every surface shows it at once; a refusal of the
// brick (HELD, EXISTS) stays in `failure`, as it said it.
import type { PersonaView } from "../utils/assignments";

export function useAgentPersona(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure, run } = useAct();
  const personas = ref<PersonaView[]>([]);
  const faces = ref<string[]>([]);   // the images of the instance a face may be: the avatars it pulled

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
    /** An empty word: no persona. */
    cast: (word: string) => act(() => api.edit(id.value, { persona: word })),
    /** Creates the persona (no `word`) or rewrites it; true when it is written. */
    write: (word: string, name: string, face: string, personality: string) =>
      act(() => (word ? api.writePersona(word, { name: name.trim(), face, personality: personality.trim() }) : api.createPersona({ name: name.trim(), face, personality: personality.trim() }))),
    rename: (word: string, to: string) => act(() => api.renamePersona(word, to.trim())),
    drop: (word: string) => act(() => api.dropPersona(word)),
  };
}
