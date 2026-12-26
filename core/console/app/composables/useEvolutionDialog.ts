import type { Schemas } from "~/utils/gateway.gen";

/** `last` given (card 669): the request reads that many ended cards, and its text may be empty. */
export function useEvolutionDialog(from: () => string, last?: Ref<number>) {
  const evolution = useEvolution();
  const open = ref(false);
  const message = ref("");
  const files = ref<File[]>([]);
  const { busy, failure, run } = useAct();
  const lead = useLead();
  return {
    open, message, files, busy, failure,
    available: evolution.available, target: evolution.target,
    async submit(): Promise<boolean> {
      if (!last && !message.value.trim()) return false;
      const go = lead();
      let made: Schemas["Requested"] | undefined;
      if (!(await run(async () => { made = await evolution.ask(message.value, files.value, from(), last?.value); }))) return false;
      open.value = false; message.value = ""; files.value = [];
      if (made) await go(`/cards/${made.card.id}?vue=echange`);
      return true;
    },
  };
}
