// The Director sets an agent's model and effort from its page: one click writes its file (`PATCH /agents/{id}`), then the page reads the
// agent again (`done`) so that every surface shows it at once. A refusal of the brick stays in `failure`, as it said it (`refused` for a switch of harness: the brick's words, which the page says with the link to the account); a switch also says what it removed from the file (`dropped`). `saved` counts the
// successes: the note under the groups keys its « Enregistré. » on it, which a CSS animation then fades (no timer here).
// `fields` says where each field stands, and it holds (no timer): `saving` from the click until the page is read again (the write and the
// read are a few milliseconds; what takes long is the publication of the draft, which the page says beside it), `taken` once it is read
// back, `refused` with the brick's words. A field keeps its state until its own next click.
export type SettingsField = "harness" | "model" | "effort";
export type FieldState = { state: "saving" | "taken" | "refused"; value: string; why: string };

export function useAgentSettings(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure: said, run } = useAct();
  const saved = ref(0);
  const dropped = ref<{ key: string; value: string }[]>([]);   // what the last switch of harness removed from the file
  const harnessSaid = ref(false);                              // whether the last write asked for a harness: its refusal has its own place
  const failure = computed(() => (harnessSaid.value ? "" : said.value));
  const refused = computed(() => (harnessSaid.value ? said.value : ""));
  const fields = ref<Partial<Record<SettingsField, FieldState>>>({});
  const mark = (field: SettingsField, state: FieldState["state"], value: string, why = "") => { fields.value = { ...fields.value, [field]: { state, value, why } }; };

  /** Returns true when the file is written. A field left out is not touched; an empty one is « the default » and removes its key. */
  async function save(body: { harness?: string; model?: string; effort?: string }): Promise<boolean> {
    harnessSaid.value = body.harness !== undefined;
    dropped.value = [];
    const asked = (["harness", "model", "effort"] as const).filter((f) => body[f] !== undefined);
    for (const f of asked) mark(f, "saving", body[f]!);
    let edited: { dropped: { key: string; value: string }[] } | undefined;
    if (!(await run(async () => { edited = await api.edit(id.value, body); }))) {
      for (const f of asked) mark(f, "refused", body[f]!, said.value);
      return false;
    }
    dropped.value = edited?.dropped ?? [];
    try { await done(); } finally { for (const f of asked) mark(f, "taken", body[f]!); }   // written: taken even if the read fails
    saved.value += 1;
    return true;
  }

  return { busy, failure, refused, dropped, saved, fields, save };
}
