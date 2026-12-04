import type { Learning } from "../utils/assignments";

// Ask an agent to learn from its assignments (ADR 0042, D8), from its page: the dialog open or not, the Director's choice, the sending.
// Once the request is accepted, it opens a page to follow (`made`, the gateway's answer) and the Director is led to the card's conversation with its handler. A refusal of
// the brick stays in `failure`, the dialog open.
export function useAgentLearning(id: Ref<string>) {
  const api = useAssignmentsApi();
  const form = ref<Required<Learning>>(emptyLearning());
  const open = ref(false);
  const { busy, failure, run } = useAct();

  /** Returns true when the learning is opened and the Director led to it. */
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
