// The act is none when the deposit has no wider context, so that `c` stays « Nouvelle carte » (a command without an act is not bound). Nothing is kept past the visit: no storage, no request.
type Deposit = Parameters<typeof cardContextKeys>[0];

export function useCardContexts(deposit: () => Deposit | undefined) {
  const contexts = ref(new Set<string>());
  const toggle = () => {
    const keys = deposit() ? cardContextKeys(deposit()!) : [];
    return keys.length ? () => { contexts.value = cardContextsToggled(contexts.value, keys); } : undefined;
  };
  return { contexts, toggle };
}
