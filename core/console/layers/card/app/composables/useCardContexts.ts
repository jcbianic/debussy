// The wider contexts of a questionnaire that are unfolded (keys of deposit and question, `cardContextKey`), and the act of `c` on the
// current deposit: it opens them all when one is shut, else shuts them all. Nothing is kept past the visit: no storage, no request.
// The act is none when the deposit has no wider context, so that `c` stays « Nouvelle carte » (a command without an act is not bound).
type Deposit = Parameters<typeof cardContextKeys>[0];

export function useCardContexts(deposit: () => Deposit | undefined) {
  const contexts = ref(new Set<string>());
  const toggle = () => {
    const keys = deposit() ? cardContextKeys(deposit()!) : [];
    return keys.length ? () => { contexts.value = cardContextsToggled(contexts.value, keys); } : undefined;
  };
  return { contexts, toggle };
}
