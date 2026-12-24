import type { Schemas } from "~/utils/gateway.gen";

export function useEvolutionDialog(from: () => string) {
  const evolution = useEvolution();
  const open = ref(false);
  const message = ref("");
  const files = ref<File[]>([]);
  const { busy, failure, run } = useAct();
  return {
    open, message, files, busy, failure,
    available: evolution.available, target: evolution.target,
    async submit(): Promise<boolean> {
      if (!message.value.trim()) return false;
      let made: Schemas["Requested"] | undefined;
      if (!(await run(async () => { made = await evolution.ask(message.value, files.value, from()); }))) return false;
      open.value = false; message.value = ""; files.value = [];
      if (made) await navigateTo(`/cards/${made.card.id}?vue=echange`);
      return true;
    },
  };
}
