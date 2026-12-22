import type { Learning } from "../utils/assignments";

export function useAgentLearning(id: Ref<string>) {
  const api = useAssignmentsApi();
  const form = ref<Required<Learning>>(emptyLearning());
  const open = ref(false);
  const { busy, failure, run } = useAct();

  async function submit(): Promise<boolean> {
    let made: Awaited<ReturnType<typeof api.learn>> | undefined;
    if (!(await run(async () => { made = await api.learn(id.value, toLearningRequest(form.value)); }))) return false;
    open.value = false;
    form.value = emptyLearning();
    if (made) await navigateTo(cardTabPath(made, CARD_TALK_TAB));
    return true;
  }

  return { form, open, busy, failure, submit };
}
