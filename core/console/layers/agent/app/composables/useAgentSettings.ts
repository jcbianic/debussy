// one click writes the file (`PATCH /agents/{id}`), then the page is read again (`done`) so that every surface shows it at once
export type SettingsField = "harness" | "model" | "effort";
export type FieldState = { state: "saving" | "taken" | "refused"; value: string; why: string };

export function useAgentSettings(id: Ref<string>, done: () => Promise<unknown>) {
  const api = useAssignmentsApi();
  const { busy, failure: said, run } = useAct();
  const dropped = ref<{ key: string; value: string }[]>([]);
  const harnessSaid = ref(false);
  const failure = computed(() => (harnessSaid.value ? "" : said.value));
  const refused = computed(() => (harnessSaid.value ? said.value : ""));
  const fields = ref<Partial<Record<SettingsField, FieldState>>>({});
  const mark = (field: SettingsField, state: FieldState["state"], value: string, why = "") => { fields.value = { ...fields.value, [field]: { state, value, why } }; };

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
    return true;
  }

  return { busy, failure, refused, dropped, fields, save };
}
