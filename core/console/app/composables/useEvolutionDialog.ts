// The gesture « Demander une évolution » (ADR 0101) as a dialog of any surface but the board's panel: the draft, the request asked from the place
// `from` names (`board:<id>`, `agent:<id>`, `card:<n>`, `instance`) through useEvolution, and, once the card is born, the Director led to its
// conversation with its handler. A refusal stays in `failure`, the dialog open and the draft kept. The page owns it and hands it to AskEvolutionDialog.
export function useEvolutionDialog(from: () => string) {
  const evolution = useEvolution();
  const open = ref(false);
  const message = ref("");
  const files = ref<File[]>([]);
  const { busy, failure, run } = useAct();
  return {
    open, message, files, busy, failure,
    available: evolution.available, target: evolution.target,
    /** Returns true when the card is opened and the Director led to its conversation. */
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
