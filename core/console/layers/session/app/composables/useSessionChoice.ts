// lives with the owner, not in the pane: the slideover unmounts its content on closing and a recruit's panel on each tab, and the chosen conversation must outlive them
interface Choosable { name: string; archived?: boolean; current?: unknown }
/** `conversations`: the owner's, newest first; `byDefault`: the one shown until another is picked (absent: the newest not archived). */
export function useSessionChoice<C extends Choosable>(conversations: MaybeRefOrGetter<C[]>, byDefault?: MaybeRefOrGetter<C | null | undefined>) {
  const picked = ref("");
  const fresh = ref(false);
  const fallback = computed(() => (byDefault ? toValue(byDefault) : toValue(conversations).find((c) => !c.archived)) ?? null);
  const session = computed<C["current"] | null>(() => (fresh.value ? null : picked.value ? toValue(conversations).find((c) => c.name === picked.value)?.current ?? null : fallback.value?.current ?? null));
  const selected = computed(() => (fresh.value ? "" : picked.value || fallback.value?.name || ""));
  const target = computed<{ conversation?: string; new?: boolean }>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : {}));
  const pick = (name: string) => { picked.value = name; fresh.value = false; };
  const begin = () => { fresh.value = true; };
  const reset = () => { picked.value = ""; fresh.value = false; };
  const born = () => { if (fresh.value) { picked.value = toValue(conversations)[0]?.name ?? ""; fresh.value = false; } };
  return { picked, fresh, session, selected, target, pick, begin, reset, born };
}
