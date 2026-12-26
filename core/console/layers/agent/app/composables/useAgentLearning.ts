import type { Learning } from "../utils/assignments";

export function useAgentLearning(id: Ref<string>) {
  const api = useAssignmentsApi();
  const form = ref<Required<Learning>>(emptyLearning());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const lead = useLead();

  async function submit(): Promise<boolean> {
    const go = lead();
    let made: Awaited<ReturnType<typeof api.learn>> | undefined;
    if (!(await run(async () => { made = await api.learn(id.value, toLearningRequest(form.value)); }))) return false;
    open.value = false;
    form.value = emptyLearning();
    if (made) await go(cardTabPath(made, CARD_TALK_TAB));
    return true;
  }

  return { form, open, busy, failure, submit };
}
